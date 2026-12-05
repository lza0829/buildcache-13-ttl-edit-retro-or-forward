import React, { useEffect, useState } from "react";
import { api } from "../api";

function kindTag(kind) {
  let cls = "tag-miss";
  if (kind === "源失拒收") cls = "tag-reject";
  else if (kind === "离源命中") cls = "tag-off";
  else if (kind === "命中判") cls = "tag-hit";
  else if (kind === "策钉") cls = "tag-off";
  return <span className={`tag ${cls}`}>{kind}</span>;
}

export default function Ledger() {
  const [list, setList] = useState([]);
  const load = async () => setList((await api.events(1)).列表 || []);
  useEffect(() => { load().catch(console.error); }, []);
  return (
    <div>
      <h1>台账读</h1>
      <p className="lead">变更、命中、作废、源态与策钉事件；「源失拒收」与「离源命中」分账可见。</p>
      <div className="row"><button className="secondary" onClick={load}>刷新</button></div>
      <div className="panel">
        <table>
          <thead><tr><th>ID</th><th>种类</th><th>详情</th><th>时间</th></tr></thead>
          <tbody>{list.map((x) => (<tr key={x.id}><td>{x.id}</td><td>{kindTag(x.kind)}</td><td>{x.detail}</td><td>{x.at}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
