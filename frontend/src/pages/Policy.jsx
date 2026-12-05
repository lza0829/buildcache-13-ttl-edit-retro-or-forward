import React, { useEffect, useState } from "react";
import { api } from "../api";

const RULE_SOURCE_REQUIRED = "必须源在";
const RULE_TRUST_CELL = "听格有效";

export default function Policy() {
  const [p, setP] = useState(null);
  const [msg, setMsg] = useState("");
  const [savedRule, setSavedRule] = useState("");
  const load = async () => {
    const r = await api.policy();
    setP(r);
    setSavedRule(r.src_gone_rule || r.源失命中听法 || "");
  };
  useEffect(() => { load().catch(console.error); }, []);
  const save = async () => {
    const rule = p.src_gone_rule || p.源失命中听法 || RULE_SOURCE_REQUIRED;
    const r = await api.setPolicy({
      上限条数: +p.max_entries,
      TTL分钟: +p.ttl_min,
      自动作废: p.auto_invalidate,
      冻结: p.freeze,
      源失命中听法: rule,
    });
    setP(r);
    setSavedRule(r.src_gone_rule || rule);
    setMsg(JSON.stringify(r, null, 2));
  };
  if (!p) return <div>加载中…</div>;
  const rule = p.src_gone_rule || p.源失命中听法 || RULE_SOURCE_REQUIRED;
  return (
    <div>
      <h1>策钉页</h1>
      <p className="lead">缓存上限、TTL、自动作废、冻结，以及源失之后命中判只听的那一枚权威听法。</p>

      <div className="panel rule-panel">
        <div className="rule-title">源失命中听法
          <span className="rule-current">已在册：{savedRule || rule}</span>
        </div>
        <p className="rule-desc">
          当变更加里某键对应的源行被标成「已删除 / 已撤出」（源侧 gone），而缓存格仍显示有效、产物指纹仍在时，
          再裁该键只按下方这枚听法裁决；TTL 分钟数、旁读名单、手工作废钮都不能替代它。改选后点「保存策钉」落库，整页重进仍在。
        </p>
        <div className="rule-explain">
          <div className={`rule-explain-item ${rule === RULE_SOURCE_REQUIRED ? "on" : ""}`}>
            <b>{RULE_SOURCE_REQUIRED}</b>
            <span>命中必须先看见源仍在册。源 gone 确认后再裁 src-absent-02 一律判「源失拒收 / 未命中」，击次差为 0，禁止仅凭格有效继续命中或借旧指纹加击次。</span>
          </div>
          <div className={`rule-explain-item ${rule === RULE_TRUST_CELL ? "on" : ""}`}>
            <b>{RULE_TRUST_CELL}</b>
            <span>源 gone 之后，只要缓存格仍标有效且旧指纹可引用，再裁必须判「离源命中」并加击次（差为 1）、沿用旧指纹；禁止只因源侧 gone 把成功命中改成未命中。</span>
          </div>
        </div>
      </div>

      <div className="row">
        <label className="rule-select-label">源失命中听法
          <select
            data-testid="src-gone-rule-select"
            aria-label="源失命中听法"
            value={rule}
            onChange={(e) => setP({ ...p, src_gone_rule: e.target.value, 源失命中听法: e.target.value })}
          >
            <option value={RULE_SOURCE_REQUIRED}>{RULE_SOURCE_REQUIRED}</option>
            <option value={RULE_TRUST_CELL}>{RULE_TRUST_CELL}</option>
          </select>
        </label>
        <label>上限条数<input type="number" value={p.max_entries} onChange={(e) => setP({ ...p, max_entries: e.target.value })} /></label>
        <label>TTL分钟<input type="number" value={p.ttl_min} onChange={(e) => setP({ ...p, ttl_min: e.target.value })} /></label>
        <label>自动作废
          <select value={p.auto_invalidate} onChange={(e) => setP({ ...p, auto_invalidate: e.target.value })}>
            <option>是</option><option>否</option>
          </select>
        </label>
        <label>冻结
          <select value={p.freeze} onChange={(e) => setP({ ...p, freeze: e.target.value })}>
            <option>否</option><option>是</option>
          </select>
        </label>
        <button onClick={save}>保存策钉</button>
        <button className="secondary" onClick={load}>重读</button>
      </div>
      {msg && <div className="msg">{msg}</div>}
    </div>
  );
}
