//! Embedding and rerank protocol contracts with strict index compatibility checks (P1-M02).

use serde::{Deserialize, Serialize};
use thiserror::Error;

#[derive(Debug, Error, PartialEq, Eq)]
pub enum EmbeddingError {
    #[error("embedding model mismatch: index={index}, incoming={incoming}")]
    ModelMismatch { index: String, incoming: String },
    #[error("embedding version drift: index={index}, incoming={incoming}")]
    VersionDrift { index: String, incoming: String },
    #[error("embedding dimension mismatch: index={index}, incoming={incoming}")]
    DimensionMismatch { index: usize, incoming: usize },
    #[error("embedding normalization mismatch")]
    NormalizationMismatch,
    #[error("embedding vector contains non-finite value")]
    NonFiniteValue,
    #[error("embedding vector is not unit-normalized")]
    NotNormalized,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct IndexSpec {
    pub model_id: String,
    pub model_version: String,
    pub dimension: usize,
    pub normalized: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct EmbeddingVector {
    pub id: String,
    pub values: Vec<f32>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct RerankItem {
    pub id: String,
    pub score: f32,
}

/// Fail closed unless model, version, dimension, and normalization all match exactly.
pub fn verify_index_compatibility(
    index: &IndexSpec,
    incoming: &IndexSpec,
) -> Result<(), EmbeddingError> {
    if index.model_id != incoming.model_id {
        return Err(EmbeddingError::ModelMismatch {
            index: index.model_id.clone(),
            incoming: incoming.model_id.clone(),
        });
    }
    if index.model_version != incoming.model_version {
        return Err(EmbeddingError::VersionDrift {
            index: index.model_version.clone(),
            incoming: incoming.model_version.clone(),
        });
    }
    if index.dimension != incoming.dimension {
        return Err(EmbeddingError::DimensionMismatch {
            index: index.dimension,
            incoming: incoming.dimension,
        });
    }
    if index.normalized != incoming.normalized {
        return Err(EmbeddingError::NormalizationMismatch);
    }
    Ok(())
}

/// Validate one vector against an `IndexSpec` (dimension, finiteness, unit norm).
pub fn validate_vector(spec: &IndexSpec, vec: &EmbeddingVector) -> Result<(), EmbeddingError> {
    if vec.values.len() != spec.dimension {
        return Err(EmbeddingError::DimensionMismatch {
            index: spec.dimension,
            incoming: vec.values.len(),
        });
    }
    let mut sum_sq = 0.0f64;
    for &v in &vec.values {
        if !v.is_finite() {
            return Err(EmbeddingError::NonFiniteValue);
        }
        let vf = f64::from(v);
        sum_sq += vf * vf;
    }
    if spec.normalized {
        let norm = sum_sq.sqrt();
        if (norm - 1.0).abs() > 1e-2 {
            return Err(EmbeddingError::NotNormalized);
        }
    }
    Ok(())
}
