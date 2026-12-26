import { useEffect, useRef, useState } from "react";
import type { Desk } from "./ResearchBar";
import type { Evidence } from "./contracts/studio-contract";

type Props = Pick<Desk, "s" | "save"> & {
  start?: boolean;
  locate: (item: Evidence) => void;
  manuscript: () => void;
};

export function DemoGuide({ s, start, locate, save, manuscript }: Props) {
  const demo = s.work!.demo!;
  const dialog = useRef<HTMLDialogElement>(null);
  const [feedback, setFeedback] = useState(demo.feedback ?? "");
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    if (start) dialog.current?.showModal();
  }, [start]);

  const labels = ["1845 年德文手稿", "1888 年德文刊本", "2007 年英译本"];
  const byId = new Map(s.evidence.map((item) => [item.id, item]));
  function jump(item: Evidence) {
    dialog.current?.close();
    locate(item);
  }

  return (
    <>
      <button type="button" onClick={() => dialog.current?.showModal()}>《提纲》导览</button>
      <dialog ref={dialog} className="rt-dialog" aria-label="《提纲》快速导览">
        <header className="rt-dialog-header">
          <strong>第三条中的“自我改变”</strong>
          <button type="button" className="btn" onClick={() => dialog.current?.close()}>返回工作区</button>
        </header>
        <div className="rt-main rt-panel rt-stack rt-demo-body">
          <p>点击任一引文定位原文。先对照两份德文，再看英译本如何处理这处差异。</p>
          {demo.guide.map((id, index) => {
            const item = byId.get(id);
            return item && (
              <section key={id} className="rt-card rt-stack">
                <button type="button" className="btn" onClick={() => jump(item)}>
                  回查{labels[index]}
                </button>
                <p lang={index === 2 ? "en" : "de"}>{item.quote}</p>
              </section>
            );
          })}
          <h3>如何解释这处异文？</h3>
          <p>一种解释认为刊本弱化了自我改变的维度。另一种解释把它看作编辑压缩。仅凭第三条，能否判断改动的动机？</p>
          <p>本导览根据展示稿重建。中英文稿和中文长稿均为 AI 辅助待审稿。</p>
          <button type="button" className="btn btn-primary" onClick={() => {
            dialog.current?.close();
            manuscript();
          }}>编辑并导出中英文待审稿</button>
          <details className="rt-disclosure">
            <summary>{demo.longTitle}</summary>
            {demo.longText.split("\n\n").map((paragraph, index) => (
              <p key={index}>{paragraph.split(/\[\[([0-9a-f]{16})\]\]/g).map((part, i) => {
                const item = i % 2 ? byId.get(part) : undefined;
                return item ? (
                  <button className="btn btn-sm" type="button" key={i} onClick={() => jump(item)}>
                    回查第 {item.line} 行
                  </button>
                ) : part;
              })}</p>
            ))}
          </details>
          <details className="rt-disclosure">
            <summary>版本、署名与许可</summary>
            {demo.sources.map((src) => (
              <p key={src.hash}>{src.title} · {src.author} · {src.license}<br />
                {src.url}<br />SHA-256 {src.hash}
              </p>
            ))}
          </details>
          <label>试用反馈
            <textarea rows={3} maxLength={2000} value={feedback} onChange={(event) => {
              setFeedback(event.target.value);
              setSaved(false);
            }} />
          </label>
          <button type="button" className="btn" disabled={!feedback.trim()} onClick={async () => {
            setSaved(Boolean(await save("demoFeedback", { text: feedback })));
          }}>保存本地反馈</button>
          {saved && <p role="status">已保存到当前项目。</p>}
          <p>公开反馈可复制到 GitHub Issues。请只提交操作步骤和错误现象。</p>
          <a href="https://github.com/si126048/scriptorium-agent/issues/new" target="_blank" rel="noreferrer">
            打开 GitHub 反馈入口
          </a>
        </div>
      </dialog>
    </>
  );
}
