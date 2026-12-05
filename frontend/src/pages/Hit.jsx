import React, { useEffect, useState } from "react";
import { api } from "../api";

function verdictClass(r) {
  const v = r?.裁决 || r?.裁决标记 || "";
  if (v === "源失拒收") return "v-reject";
  if (v === "离源命中") return "v-off";
  if (v === "冻结拒裁") return "v-frozen";
  if (v === "未命中" || v === "强制未命中") return "v-miss";
  return "v-hit";
}

export default function Hit() {
  const [key, setKey] = useState("dig-core-01");
  const [force, setForce] = useState(false);
  const [msg, setMsg] = useState("");
  const [r, setR] = useState(null);
  const [rule, setRule] = useState("");
  useEffect(() => { api.policy().then((p) => setRule(p.src_gone_rule || p.源失命中听法 || "")).catch(console.error); }, []);
  const go = async () => {
    const res = await api.hit({ 工程ID: 1, 键摘要: key, 强制未命中: force });
    setR(res);
    setMsg(JSON.stringify(res, null, 2));
  };
  const cls = verdictClass(r);
  return (
    <div>
      <h1>命中判</h1>
      <p className="lead">按键摘要裁决命中复用或未命中落格。源行已 gone 的键，只按策钉页「源失命中听法」裁决。</p>
      <div className="row">
        <label>键摘要<input value={key} onChange={(e) => setKey(e.target.value)} /></label>
        <label>强制未命中
          <select value={force ? "是" : "否"} onChange={(e) => setForce(e.target.value === "是")}>
            <option>否</option><option>是</option>
          </select>
        </label>
        <button onClick={go}>裁决</button>
        {rule && <span className="tag tag-hit" style={{ fontSize: 13, padding: "6px 12px" }}>当前源失命中听法：{rule}</span>}
      </div>
      {r && (
        <div className={`verdict-card ${cls}`}>
          <div className="v-mark">{r.裁决 || r.命中 || "-"}</div>
          <div className="v-body">
            <div><b>本笔标记：</b>{r.裁决 || r.裁决标记 || "-"}　<b>命中：</b>{r.命中}</div>
            <div>{r.说明}</div>
            <div className="v-sub">
              任务ID {r.任务ID ?? "-"}
              {r.源态 ? `　源态：${r.源态}` : ""}
              {r.听法 ? `　听法：${r.听法}` : ""}
              {r.产物指纹 ? `　指纹：${r.产物指纹}` : ""}
            </div>
          </div>
          <div className="v-delta">
            <div className="n">{r.击次差 ?? "-"}</div>
            <div className="l">本笔击次差{r.缓存击次 != null ? `（格内现 ${r.缓存击次}）` : ""}</div>
          </div>
        </div>
      )}
      {msg && <div className="msg">{msg}</div>}
    </div>
  );
}
