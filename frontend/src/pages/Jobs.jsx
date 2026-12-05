import React, { useEffect, useState } from "react";
import { api } from "../api";

function markTag(j) {
  const v = j.verdict || (j.cache_hit === "是" ? "命中" : "未命中");
  let cls = "tag-miss";
  if (v === "源失拒收") cls = "tag-reject";
  else if (v === "离源命中") cls = "tag-off";
  else if (v === "命中" || v === "在册命中") cls = "tag-hit";
  return <span className={`tag ${cls}`}>{v}</span>;
}

export default function Jobs() {
  const [list, setList] = useState([]);
  const load = async () => setList((await api.jobs(1)).列表 || []);
  useEffect(() => { load().catch(console.error); }, []);
  return (
    <div>
      <h1>编译队</h1>
      <p className="lead">命中判与半编收口产生的任务行；本笔标记跟随该笔命中 / 未命中走。</p>
      <div className="row"><button className="secondary" onClick={load}>刷新</button></div>
      <div className="panel">
        <table>
          <thead><tr><th>ID</th><th>种类</th><th>态</th><th>缓存命中</th><th>本笔标记</th><th>时间</th></tr></thead>
          <tbody>{list.map((x) => (<tr key={x.id}><td>{x.id}</td><td>{x.kind}</td><td>{x.state}</td><td>{x.cache_hit}</td><td>{markTag(x)}</td><td>{x.at}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
