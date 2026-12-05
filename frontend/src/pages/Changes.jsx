import React, { useEffect, useState } from "react";
import { api } from "../api";

const GONE_WORDS = ["已删除", "已撤出", "已移除", "已下线", "删除", "撤出", "撤", "删", "gone", "deleted", "withdrawn", "removed", "absent"];

function goneLabel(x) {
  for (const col of [x.source_state, x.state]) {
    const s = String(col || "").toLowerCase();
    if (s && GONE_WORDS.some((w) => s.includes(w.toLowerCase()))) return col;
  }
  return x.source_state && x.source_state !== "在册" ? x.source_state : "在册";
}

function tagClass(label) {
  if (/源失拒收/.test(label)) return "tag-reject";
  if (/离源命中/.test(label)) return "tag-off";
  if (GONE_WORDS.some((w) => String(label).toLowerCase().includes(w.toLowerCase()))) return "tag-reject";
  return "tag-hit";
}

export default function Changes() {
  const [list, setList] = useState([]);
  const [path, setPath] = useState("src/core/a.c");
  const [digest, setDigest] = useState("dig-core-new");
  const [markKey, setMarkKey] = useState("src-absent-02");
  const [markState, setMarkState] = useState("已删除");
  const [msg, setMsg] = useState("");
  const load = async () => setList((await api.changes(1)).列表 || []);
  useEffect(() => { load().catch(console.error); }, []);
  const submit = async () => {
    const r = await api.addChange({ 工程ID: 1, 路径: path, 摘要: digest });
    setMsg(JSON.stringify(r, null, 2));
    await load();
  };
  const markByKey = async () => {
    const r = await api.setSourceState({ 工程ID: 1, 键摘要: markKey, 源态: markState });
    setMsg(JSON.stringify(r, null, 2));
    await load();
  };
  const markRow = async (id, state) => {
    const r = await api.setSourceState({ 工程ID: 1, 变更ID: id, 源态: state });
    setMsg(JSON.stringify(r, null, 2));
    await load();
  };
  return (
    <div>
      <h1>变更加</h1>
      <p className="lead">源文件变更入队；源行的在册 / 已删除 / 已撤出状态是命中判源失权威的唯一源侧依据。</p>
      <div className="row">
        <label>路径<input value={path} onChange={(e) => setPath(e.target.value)} /></label>
        <label>摘要（键）<input value={digest} onChange={(e) => setDigest(e.target.value)} /></label>
        <button onClick={submit}>写入变更</button>
        <button className="secondary" onClick={load}>刷新</button>
      </div>

      <div className="panel">
        <div className="row" style={{ marginBottom: 6 }}>
          <b style={{ fontSize: 14 }}>按键标源态（夹具 gone-jia 入口）：</b>
          <label>键摘要<input value={markKey} onChange={(e) => setMarkKey(e.target.value)} style={{ minWidth: 180 }} /></label>
          <label>源态
            <select value={markState} onChange={(e) => setMarkState(e.target.value)}>
              <option>已删除</option>
              <option>已撤出</option>
              <option>在册</option>
            </select>
          </label>
          <button onClick={markByKey}>标源态</button>
        </div>
      </div>

      <div className="panel">
        <table>
          <thead><tr><th>ID</th><th>路径</th><th>摘要</th><th>编译态</th><th>源态</th><th>时间</th><th>源态操作</th></tr></thead>
          <tbody>{list.map((x) => {
            const gl = goneLabel(x);
            const gone = gl !== "在册";
            return (
              <tr key={x.id} style={gone ? { background: "rgba(181,70,47,0.05)" } : undefined}>
                <td>{x.id}</td>
                <td>{x.path}</td>
                <td>{x.digest}</td>
                <td>{x.state}</td>
                <td><span className={`tag ${tagClass(gl)}`}>{gl}{gone ? " · gone" : ""}</span></td>
                <td>{x.at}</td>
                <td>
                  <div className="row" style={{ margin: 0, gap: 6 }}>
                    <button className="secondary" style={{ padding: "6px 10px", fontSize: 13 }} onClick={() => markRow(x.id, "已删除")}>标删除</button>
                    <button className="secondary" style={{ padding: "6px 10px", fontSize: 13 }} onClick={() => markRow(x.id, "已撤出")}>标撤出</button>
                    <button className="secondary" style={{ padding: "6px 10px", fontSize: 13 }} onClick={() => markRow(x.id, "在册")}>恢复在册</button>
                  </div>
                </td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      {msg && <div className="msg">{msg}</div>}
    </div>
  );
}
