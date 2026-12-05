import React, { useEffect, useState } from "react";
import { api } from "../api.js";

// 同键幂等钉模块挂在问询池页：问号计数与析情屏幂等徽同响应（同取 /api/情概况）。
// 旁路幂等册不落库、不进菜单——旁路菜单顶替不了幂等水位。
export default function 问询池() {
  const [rows, setRows] = useState([]);
  const [g, setG] = useState(null);
  const [名键, 设名键] = useState("svc.local");
  const [错, set错] = useState("");
  const [信, set信] = useState("");

  const 刷 = async () => {
    // 一次概况、一次列表：问号计数与幂等徽同源
    const [池, 概况] = await Promise.all([
      api("/api/列表/问询池"),
      api("/api/情概况"),
    ]);
    setRows(池);
    setG(概况);
  };
  useEffect(() => { 刷().catch((e) => set错(e.message)); }, []);

  const 动作 = async (path, body) => {
    set错("");
    set信("");
    try {
      const r = await api(path, { method: "POST", body: JSON.stringify(body) });
      set信(JSON.stringify(r));
      await 刷();
    } catch (e) {
      set错(e.message); // 错码：问询幂等破
    }
  };

  const cols = rows[0] ? Object.keys(rows[0]) : [];
  return (
    <div className="卡">
      <h2>问询池</h2>
      {g && (
        <ul className="徽">
          <li><b>{g.问询}</b><span>问号（同析情屏）</span></li>
          <li><b>{g.幂钉}</b><span>幂钉（前缀幂钉）</span></li>
          <li><b>{g.残钉}</b><span>残钉</span></li>
          <li><b>{g.同窗键 ?? "—"}</b><span>同窗键</span></li>
          <li><b>{g.顶世代 ?? "—"}</b><span>顶窗世代</span></li>
        </ul>
      )}
      <div className="行">
        <input
          value={名键}
          onChange={(e) => 设名键(e.target.value)}
          placeholder="名键"
          aria-label="名键"
        />
        <button onClick={() => 动作("/api/开同窗", { 名键 })}>开同窗</button>
        <button className="珀" onClick={() => 动作("/api/撕同窗钉", { 名键 })}>
          撕同窗钉
        </button>
        <button className="次" onClick={() => 动作("/api/幂等清残", {})}>清残</button>
        <button className="次" onClick={刷}>刷新</button>
      </div>
      {错 && <div className="错">{错}</div>}
      {信 && <div className="信">{信}</div>}
      <table>
        <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className={r.钉号 ? "" : "残"}>
              {cols.map((c) => <td key={c}>{String(r[c])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
