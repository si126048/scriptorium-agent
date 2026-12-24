//! Offline routing. No network transport or secret values in the catalog.
pub mod embedding;
pub mod http_loopback;
pub mod protocol;
pub mod reliability;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;
use thiserror::Error;
use url::Url;

#[derive(Debug, Error, PartialEq)]
pub enum Error {
    #[error("invalid catalog or endpoint")]
    Invalid,
    #[error("ambiguous profile or alias")]
    Conflict,
    #[error("profile or role not found")]
    Missing,
    #[error("project policy denies this route")]
    Denied,
    #[error("missing capability or output limit exceeded")]
    Unsupported,
    #[error("provider credential unavailable")]
    Credential,
    #[error("only synthetic mock requests can execute offline")]
    Offline,
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq)]
pub enum Protocol {
    Mock,
    Responses,
    Messages,
    Gemini,
    ChatCompletions,
}
#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq, PartialOrd, Ord)]
pub enum Capability {
    Text,
    Tools,
    Json,
    Streaming,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Profile {
    pub id: String,
    pub provider: String,
    pub deployment: String,
    pub model: String,
    pub region: String,
    pub protocol: Protocol,
    pub endpoint: Option<String>,
    pub credential_env: Option<String>,
    pub max_tokens: u32,
    pub capabilities: BTreeSet<Capability>,
    pub aliases: Vec<String>,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Catalog {
    pub version: u32,
    pub profiles: Vec<Profile>,
    pub roles: BTreeMap<String, String>,
}

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Class {
    Synthetic,
    LocalOnly,
    ApprovedForCloud,
}
pub struct Request<'a> {
    pub id: &'a str,
    pub role: &'a str,
    pub profile: Option<&'a str>,
    pub class: Class,
    pub required: BTreeSet<Capability>,
    pub max_tokens: u32,
}
#[derive(Default)]
pub struct Policy {
    // Exact origin and deployment authorization. An unconfigured project is offline.
    pub allowed: BTreeSet<(String, String, String, String)>,
}
#[derive(Debug, Serialize)]
pub struct Response {
    pub request_id: String,
    pub deployment: String,
    pub text: String,
    pub cost_micros: Option<u64>,
    pub synthetic: bool,
}

fn valid(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 128
        && s.bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"._-:/".contains(&c))
}
impl Profile {
    fn local(&self) -> Result<bool, Error> {
        if self.protocol == Protocol::Mock {
            return if self.endpoint.is_none() && self.credential_env.is_none() {
                Ok(true)
            } else {
                Err(Error::Invalid)
            };
        }
        let raw = self.endpoint.as_deref().ok_or(Error::Invalid)?;
        let url = Url::parse(raw).map_err(|_| Error::Invalid)?;
        if !url.username().is_empty()
            || url.password().is_some()
            || url.query().is_some()
            || url.fragment().is_some()
            || raw.contains('@')
            || raw.contains('\\')
            || raw.chars().any(char::is_whitespace)
        {
            return Err(Error::Invalid);
        }
        match url.host().ok_or(Error::Invalid)? {
            url::Host::Ipv4(ip) if ip.is_loopback() => Ok(true),
            url::Host::Ipv6(ip) if ip.is_loopback() => Ok(true),
            url::Host::Domain(host)
                if url.scheme() == "https"
                    && host.contains('.')
                    && !host.ends_with(".local")
                    && !host.ends_with(".localhost") =>
            {
                Ok(false)
            }
            _ => Err(Error::Invalid),
        }
        .and_then(|local| {
            if matches!(url.scheme(), "https" | "http") {
                Ok(local)
            } else {
                Err(Error::Invalid)
            }
        })
    }
    pub fn check_credential(&self) -> Result<(), Error> {
        if let Some(key) = &self.credential_env {
            if std::env::var_os(key).is_none_or(|s| s.is_empty()) {
                return Err(Error::Credential);
            }
        }
        Ok(())
    }
}
impl Catalog {
    pub fn load(path: impl AsRef<Path>) -> Result<Self, Error> {
        let data = std::fs::read(path).map_err(|_| Error::Invalid)?;
        let c: Self = serde_json::from_slice(&data).map_err(|_| Error::Invalid)?;
        c.validate()?;
        Ok(c)
    }
    pub fn save(&self, path: impl AsRef<Path>) -> Result<(), Error> {
        self.validate()?;
        let data = serde_json::to_vec_pretty(self).map_err(|_| Error::Invalid)?;
        let mut file = std::fs::File::create_new(path).map_err(|_| Error::Invalid)?;
        std::io::Write::write_all(&mut file, &data).map_err(|_| Error::Invalid)
    }
    fn validate(&self) -> Result<(), Error> {
        if self.version != 1 || self.profiles.is_empty() {
            return Err(Error::Invalid);
        }
        let mut names = BTreeSet::new();
        let mut deployments = BTreeSet::new();
        for p in &self.profiles {
            if ![&p.provider, &p.model, &p.region, &p.deployment]
                .iter()
                .all(|s| valid(s))
                || p.max_tokens == 0
            {
                return Err(Error::Invalid);
            }
            if !p.local()? && p.credential_env.is_none() {
                return Err(Error::Invalid);
            }
            if let Some(k) = &p.credential_env {
                if !k.ends_with("_API_KEY")
                    || !k
                        .bytes()
                        .all(|c| c.is_ascii_uppercase() || c.is_ascii_digit() || c == b'_')
                {
                    return Err(Error::Invalid);
                }
            }
            if !deployments.insert((&p.provider, &p.deployment, &p.region)) {
                return Err(Error::Conflict);
            }
            for n in std::iter::once(&p.id).chain(&p.aliases) {
                if !valid(n) || !names.insert(n) {
                    return Err(Error::Conflict);
                }
            }
        }
        for (role, id) in &self.roles {
            if !valid(role) || !names.contains(id) {
                return Err(Error::Missing);
            }
        }
        Ok(())
    }
    pub fn route(&self, r: &Request, policy: &Policy) -> Result<&Profile, Error> {
        self.validate()?;
        if !valid(r.id) {
            return Err(Error::Invalid);
        }
        let target = r
            .profile
            .or_else(|| self.roles.get(r.role).map(String::as_str))
            .ok_or(Error::Missing)?;
        let p = self
            .profiles
            .iter()
            .find(|p| p.id == target || p.aliases.iter().any(|a| a == target))
            .ok_or(Error::Missing)?;
        if let Some(url) = &p.endpoint {
            if (!p.local()? && r.class == Class::LocalOnly)
                || !policy.allowed.contains(&(
                    p.provider.clone(),
                    p.deployment.clone(),
                    p.region.clone(),
                    url.clone(),
                ))
            {
                return Err(Error::Denied);
            }
        }
        if r.max_tokens == 0
            || r.max_tokens > p.max_tokens
            || !r.required.is_subset(&p.capabilities)
        {
            return Err(Error::Unsupported);
        }
        Ok(p)
    }
    pub fn mock(&self, r: &Request, policy: &Policy) -> Result<Response, Error> {
        let p = self.route(r, policy)?;
        if p.protocol != Protocol::Mock || r.class != Class::Synthetic {
            return Err(Error::Offline);
        }
        Ok(Response {
            request_id: r.id.into(),
            deployment: p.deployment.clone(),
            text: "synthetic fixture".into(),
            cost_micros: Some(0),
            synthetic: true,
        })
    }
}
