from __future__ import annotations
import re
from app.db import db
from app.services.common import now, row, rows


# ── 源失命中听法（策钉页唯一权威）─────────────────────────────────────────
# 必须源在：源行确认 gone 后，再裁一律源失拒收/未命中，缓存击次不得增加。
# 听格有效：源 gone 但缓存格仍有效且旧指纹可引用时，离源命中并加击次。
RULE_SOURCE_REQUIRED = "必须源在"
RULE_TRUST_CELL = "听格有效"
RULE_CANONICAL = (RULE_SOURCE_REQUIRED, RULE_TRUST_CELL)

_RULE_ALIASES = {
    "必须源在": RULE_SOURCE_REQUIRED,
    "源在必须": RULE_SOURCE_REQUIRED,
    "必须源在册": RULE_SOURCE_REQUIRED,
    "源必须在": RULE_SOURCE_REQUIRED,
    "必须看见源在册": RULE_SOURCE_REQUIRED,
    "源在": RULE_SOURCE_REQUIRED,
    "source_required": RULE_SOURCE_REQUIRED,
    "source-first": RULE_SOURCE_REQUIRED,
    "source_first": RULE_SOURCE_REQUIRED,
    "require_source": RULE_SOURCE_REQUIRED,
    "must_source": RULE_SOURCE_REQUIRED,
    "源失拒收": RULE_SOURCE_REQUIRED,
    "听格有效": RULE_TRUST_CELL,
    "听格": RULE_TRUST_CELL,
    "格有效": RULE_TRUST_CELL,
    "信任格": RULE_TRUST_CELL,
    "格仍有效": RULE_TRUST_CELL,
    "trust_cell": RULE_TRUST_CELL,
    "trust-cell": RULE_TRUST_CELL,
    "cell_valid": RULE_TRUST_CELL,
    "cache_first": RULE_TRUST_CELL,
    "trust_cache": RULE_TRUST_CELL,
    "离源命中": RULE_TRUST_CELL,
}

_GONE_MARKERS = (
    "已删除", "已撤出", "已移除", "已下线", "已撤", "已删",
    "删除", "撤出", "移除", "下线", "撤回", "撤场",
    "删", "撤", "gone", "deleted", "withdrawn", "removed",
    "retracted", "absent",
)


def normalize_rule(value) -> str | None:
    """把策钉页/API 传来的听法归一到两枚规范值；空值返回 None；不认的值抛 ValueError。"""
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    if s in RULE_CANONICAL:
        return s
    if s in _RULE_ALIASES:
        return _RULE_ALIASES[s]
    low = s.lower().replace(" ", "").replace("-", "_")
    if low in _RULE_ALIASES:
        return _RULE_ALIASES[low]
    if "听格" in s or "格有效" in s or "格仍有效" in s:
        return RULE_TRUST_CELL
    if "源在" in s or "源必" in s or "源仍在册" in s or "源在册" in s:
        return RULE_SOURCE_REQUIRED
    raise ValueError(f"未知的源失命中听法: {value!r}")


def state_is_gone(state) -> bool:
    """源行态是否表示已删除/已撤出（夹具可能写中文态或 gone 类标记）。"""
    s = str(state or "").strip().lower()
    if not s:
        return False
    return any(m in s for m in _GONE_MARKERS)


def _norm_key(s) -> str:
    """归一化键/路径：只保留字母数字与中文，便于 src-absent-02 对上 src/absent-02 之类写法。"""
    return re.sub(r"[^0-9a-z一-鿿]+", "", str(s or "").lower())


def policy_view(conn) -> dict:
    pol = row(conn.execute("SELECT * FROM policy WHERE id=1").fetchone())
    rule = normalize_rule(pol.get("src_gone_rule")) or RULE_SOURCE_REQUIRED
    pol["src_gone_rule"] = rule
    pol["源失命中听法"] = rule
    pol["源失听法"] = rule
    return pol


def resolve_source(conn, project_id: int, key: str) -> dict:
    """在变更加（changes）里定位键对应的源行并判定源侧是否 gone。

    匹配顺序：摘要/路径精确 → 归一化精确 → 归一化包含 → 原文包含。
    源态同时看旧列 state 与新列 source_state（夹具可能只写其中一列）。
    """
    nk = _norm_key(key)
    candidates = conn.execute(
        "SELECT * FROM changes WHERE project_id=? ORDER BY id DESC", (project_id,)
    ).fetchall()
    best = None
    for c in candidates:
        d = dict(c)
        digest = d.get("digest") or ""
        path = d.get("path") or ""
        nd, np_ = _norm_key(digest), _norm_key(path)
        score = 0
        if digest == key or path == key:
            score = 100
        elif nk and (nd == nk or np_ == nk):
            score = 90
        elif nk and (nk in nd or nk in np_):
            score = 60
        elif nk and nd and nd in nk:
            score = 45
        elif key and (key in digest or key in path):
            score = 50
        if score > 0 and (best is None or score > best["_score"]):
            d["_score"] = score
            best = d
    if best is None:
        return {"found": False, "gone": False, "row": None, "state": "", "source_state": "", "源态": ""}
    state_text = best.get("state") or ""
    source_state = best.get("source_state") or ""
    gone = state_is_gone(state_text) or state_is_gone(source_state)
    label = source_state if source_state else state_text
    if gone and state_is_gone(state_text):
        label = state_text
    out_row = {k: v for k, v in best.items() if not k.startswith("_")}
    return {
        "found": True,
        "gone": gone,
        "row": out_row,
        "state": state_text,
        "source_state": source_state,
        "源态": label,
    }


def overview(project_id: int = 1) -> dict:
    with db() as conn:
        p = row(conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone())
        pol = row(conn.execute("SELECT * FROM policy WHERE id=1").fetchone())
        depth = conn.execute(
            "SELECT COUNT(*) AS c FROM cache_entries WHERE project_id=? AND state='有效'",
            (project_id,),
        ).fetchone()["c"]
        size = conn.execute(
            "SELECT COALESCE(SUM(size_kb),0) AS s FROM cache_entries WHERE project_id=? AND state='有效'",
            (project_id,),
        ).fetchone()["s"]
        return {"工程": p, "策钉": pol, "有效条数": depth, "占用KB": size}


def list_projects() -> list[dict]:
    with db() as conn:
        return rows(conn.execute("SELECT * FROM projects ORDER BY id").fetchall())


def list_modules(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM modules WHERE project_id=? ORDER BY id", (project_id,)
            ).fetchall()
        )


def list_changes(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM changes WHERE project_id=? ORDER BY id DESC LIMIT 40",
                (project_id,),
            ).fetchall()
        )


def add_change(project_id: int, path: str, digest: str) -> dict:
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO changes(project_id, path, digest, state, at) VALUES (?,?,?,?,?)",
            (project_id, path, digest, "待编", now()),
        )
        cid = cur.lastrowid
        conn.execute(
            "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
            (project_id, "变更", f"{path}:{digest}", now()),
        )
        return row(conn.execute("SELECT * FROM changes WHERE id=?", (cid,)).fetchone())


def list_jobs(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM jobs WHERE project_id=? ORDER BY id DESC LIMIT 40",
                (project_id,),
            ).fetchall()
        )


def list_cache(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM cache_entries WHERE project_id=? ORDER BY id",
                (project_id,),
            ).fetchall()
        )


def list_artifacts(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM artifacts WHERE project_id=? ORDER BY id DESC LIMIT 40",
                (project_id,),
            ).fetchall()
        )


def get_policy() -> dict:
    with db() as conn:
        return policy_view(conn)


def set_policy(**kwargs) -> dict:
    allowed = {"max_entries", "ttl_min", "auto_invalidate", "freeze", "src_gone_rule"}
    fields = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
    if "src_gone_rule" in fields:
        fields["src_gone_rule"] = normalize_rule(fields["src_gone_rule"])
    if not fields:
        return get_policy()
    sets = ", ".join(f"{k}=?" for k in fields)
    detail_parts = []
    for k, v in fields.items():
        label = "源失命中听法" if k == "src_gone_rule" else k
        detail_parts.append(f"{label}={v}")
    with db() as conn:
        conn.execute(f"UPDATE policy SET {sets} WHERE id=1", tuple(fields.values()))
        conn.execute(
            "INSERT INTO events(project_id, kind, detail, at) VALUES (1, '策钉', ?, ?)",
            (";".join(detail_parts), now()),
        )
        return policy_view(conn)


def set_change_source_state(
    project_id: int,
    change_id: int | None = None,
    key: str | None = None,
    state: str = "在册",
) -> dict:
    """变更加源态：把某条源行标成 已删除/已撤出/恢复在册（源侧 gone 的唯一写入口）。"""
    norm = str(state or "").strip()
    if not norm:
        return {"结果": "失败", "说明": "源态不能为空"}
    with db() as conn:
        cid = change_id
        target = ""
        if cid:
            row_ = conn.execute(
                "SELECT * FROM changes WHERE id=? AND project_id=?", (cid, project_id)
            ).fetchone()
            if not row_:
                return {"结果": "失败", "说明": f"变更行不存在: id={cid}"}
            target = f"变更id={cid}"
        elif key:
            src = resolve_source(conn, project_id, key)
            if not src["found"]:
                return {"结果": "失败", "说明": f"变更加中找不到键对应源行: {key}"}
            cid = src["row"]["id"]
            target = f"键={key} 变更id={cid}"
        else:
            return {"结果": "失败", "说明": "缺变更ID或键摘要"}
        # state 列是变更加页面上的源行态；source_state 是显式源态列，两列同步，
        # 这样夹具/页面无论读哪一列都能认出 gone。
        conn.execute(
            "UPDATE changes SET state=?, source_state=? WHERE id=?",
            (norm, norm, cid),
        )
        conn.execute(
            "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
            (project_id, "源态", f"{target} 源态={norm}", now()),
        )
        return {
            "结果": "完成",
            "目标": target,
            "变更ID": cid,
            "源态": norm,
            "源是否gone": state_is_gone(norm),
            "变更": row(conn.execute("SELECT * FROM changes WHERE id=?", (cid,)).fetchone()),
        }


def source_authority(project_id: int, key: str) -> dict:
    """只读权威探针：当前听法 + 该键源行态 + 缓存格 + 若现在再裁会落在哪一口。"""
    with db() as conn:
        pol = policy_view(conn)
        rule = pol["src_gone_rule"]
        src = resolve_source(conn, project_id, key)
        ent = row(
            conn.execute(
                "SELECT * FROM cache_entries WHERE project_id=? AND key_digest=? AND state='有效'",
                (project_id, key),
            ).fetchone()
        )
        if src["gone"]:
            if rule == RULE_SOURCE_REQUIRED:
                would = "源失拒收"
            elif ent and ent.get("artifact_fp"):
                art = conn.execute(
                    "SELECT id FROM artifacts WHERE project_id=? AND fingerprint=?",
                    (project_id, ent["artifact_fp"]),
                ).fetchone()
                would = "离源命中" if art else "未命中"
            else:
                would = "未命中"
        elif ent:
            would = "命中"
        else:
            would = "未命中"
        return {
            "工程ID": project_id,
            "键摘要": key,
            "听法": rule,
            "源行": src["row"],
            "源态": src["源态"],
            "源是否gone": src["gone"],
            "缓存格": ent,
            "本笔将裁": would,
        }


def _record_job(conn, project_id: int, cache_hit: str, verdict: str) -> int:
    cur = conn.execute(
        "INSERT INTO jobs(project_id, change_id, kind, state, cache_hit, verdict, at) "
        "VALUES (?,?,?,?,?,?,?)",
        (project_id, None, "命中判", "完成", cache_hit, verdict, now()),
    )
    return cur.lastrowid


def _ledger(conn, project_id: int, kind: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
        (project_id, kind, detail, now()),
    )


def _source_gone_reject(conn, project_id, key_digest, ent, src, rule) -> dict:
    """必须源在档：源已 gone，按源失拒收口，不加击次、不新落格、不借指纹续击。"""
    jid = _record_job(conn, project_id, "否", "源失拒收")
    before = ent["hits"] if ent else None
    src_id = (src.get("row") or {}).get("id")
    cell_txt = f"缓存格有效、旧击次={before}" if ent else "无有效缓存格"
    detail = (
        f"源失拒收 {key_digest}：源变更行 id={src_id} 源态={src['源态']}（gone-jia）；"
        f"听法={rule}（必须源在）；{cell_txt}；本笔按未命中/源失拒收，击次差=0"
    )
    _ledger(conn, project_id, "源失拒收", detail)
    return {
        "结果": "完成",
        "命中": "否",
        "任务ID": jid,
        "裁决": "源失拒收",
        "裁决标记": "源失拒收",
        "verdict": "source_gone_reject",
        "击次差": 0,
        "缓存击次": before,
        "击次": before,
        "源态": src["源态"],
        "源行ID": src_id,
        "听法": rule,
        "缓存格仍有效": bool(ent),
        "说明": f"源变更行已被标为「{src['源态']}」（源侧 gone 确认），"
        f"当前「源失命中听法={rule}」要求源仍在册，本笔判源失拒收，不得仅凭缓存格有效加击次。",
    }


def _off_source_hit(conn, project_id, key_digest, ent, src, rule) -> dict:
    """听格有效档：源 gone 但格仍有效、旧指纹可引用 → 离源命中，击次 +1，沿用旧指纹。"""
    before = int(ent["hits"])
    after = before + 1
    conn.execute("UPDATE cache_entries SET hits=hits+1 WHERE id=?", (ent["id"],))
    jid = _record_job(conn, project_id, "是", "离源命中")
    fp = ent["artifact_fp"]
    src_id = (src.get("row") or {}).get("id")
    detail = (
        f"离源命中 {key_digest}：源变更行 id={src_id} 源态={src['源态']}（gone-jia）；"
        f"听法={rule}（听格有效）；缓存格 id={ent['id']} 仍有效，沿用旧指纹 {fp}；"
        f"击次 {before}→{after}，击次差=1"
    )
    _ledger(conn, project_id, "离源命中", detail)
    return {
        "结果": "完成",
        "命中": "是",
        "任务ID": jid,
        "裁决": "离源命中",
        "裁决标记": "离源命中",
        "verdict": "off_source_hit",
        "击次差": 1,
        "缓存击次": after,
        "击次": after,
        "产物指纹": fp,
        "源态": src["源态"],
        "源行ID": src_id,
        "听法": rule,
        "缓存格ID": ent["id"],
        "说明": f"源行态为「{src['源态']}」（源侧已 gone），但缓存格仍标有效且旧指纹 {fp} 可引用，"
        f"按「源失命中听法={rule}」判离源命中并加击次（{before}→{after}）。",
    }


def _normal_hit(conn, project_id, key_digest, ent, src, rule) -> dict:
    conn.execute("UPDATE cache_entries SET hits=hits+1 WHERE id=?", (ent["id"],))
    after = int(ent["hits"]) + 1
    alive_src = bool(src["found"] and not src["gone"])
    verdict = "在册命中" if alive_src else "命中"
    jid = _record_job(conn, project_id, "是", verdict)
    detail = f"命中 {key_digest}" + (f"（源态={src['源态']}，源仍在册）" if alive_src else "")
    _ledger(conn, project_id, "命中判", detail)
    return {
        "结果": "完成",
        "命中": "是",
        "任务ID": jid,
        "裁决": verdict,
        "裁决标记": verdict,
        "verdict": "hit",
        "击次差": 1,
        "缓存击次": after,
        "击次": after,
        "产物指纹": ent["artifact_fp"],
        "源态": src["源态"] if src["found"] else "",
        "听法": rule,
        "说明": detail,
    }


def _miss_and_populate(conn, project_id, key_digest, force_miss, rule, src) -> dict:
    verdict = "强制未命中" if force_miss else "未命中"
    jid = _record_job(conn, project_id, "否", verdict)
    fp = f"fp-{key_digest[-4:]}-{jid}"
    size = 100 + (jid % 50)
    pol = policy_view(conn)
    depth = conn.execute(
        "SELECT COUNT(*) AS c FROM cache_entries WHERE project_id=? AND state='有效'",
        (project_id,),
    ).fetchone()["c"]
    if depth >= int(pol["max_entries"]):
        oldest = conn.execute(
            "SELECT id FROM cache_entries WHERE project_id=? AND state='有效' ORDER BY id LIMIT 1",
            (project_id,),
        ).fetchone()
        if oldest:
            conn.execute(
                "UPDATE cache_entries SET state='驱逐' WHERE id=?", (oldest["id"],)
            )
    conn.execute(
        "INSERT INTO cache_entries(project_id, key_digest, artifact_fp, size_kb, hits, state, at) VALUES (?,?,?,?,0,'有效',?)",
        (project_id, key_digest, fp, size, now()),
    )
    conn.execute(
        "INSERT INTO artifacts(project_id, job_id, name, fingerprint, size_kb, at) VALUES (?,?,?,?,?,?)",
        (project_id, jid, f"out-{jid}.o", fp, size, now()),
    )
    detail = f"未命中落缓存 {key_digest}" + ("（强制未命中）" if force_miss else "")
    _ledger(conn, project_id, "命中判", detail)
    return {
        "结果": "完成",
        "命中": "否",
        "任务ID": jid,
        "裁决": verdict,
        "裁决标记": verdict,
        "verdict": "miss",
        "击次差": 0,
        "新指纹": fp,
        "源态": src["源态"] if src.get("found") else "",
        "听法": rule,
        "说明": detail,
    }


def decide_hit(project_id: int, key_digest: str, force_miss: bool = False) -> dict:
    with db() as conn:
        pol = policy_view(conn)
        rule = pol["src_gone_rule"]
        if pol.get("freeze") == "是":
            return {
                "结果": "冻结拒裁",
                "命中": "否",
                "裁决": "冻结拒裁",
                "裁决标记": "冻结拒裁",
                "verdict": "frozen",
                "击次差": 0,
                "听法": rule,
                "说明": "策钉冻结中",
            }
        ent = row(
            conn.execute(
                "SELECT * FROM cache_entries WHERE project_id=? AND key_digest=? AND state='有效'",
                (project_id, key_digest),
            ).fetchone()
        )
        src = resolve_source(conn, project_id, key_digest)
        source_gone = bool(src["found"] and src["gone"])

        # 源失命中权威：源行已确认 gone 的同一笔，只听策钉页这枚听法，
        # 不允许「格有效就命中」与「源 gone 必拒」两套同时当真。
        if not force_miss and source_gone:
            if rule == RULE_SOURCE_REQUIRED:
                return _source_gone_reject(conn, project_id, key_digest, ent, src, rule)
            if rule == RULE_TRUST_CELL and ent and ent.get("artifact_fp"):
                art = conn.execute(
                    "SELECT id FROM artifacts WHERE project_id=? AND fingerprint=?",
                    (project_id, ent["artifact_fp"]),
                ).fetchone()
                if art:
                    return _off_source_hit(conn, project_id, key_digest, ent, src, rule)
                # 格虽有效但旧指纹已不可引用：不借指纹加击次，落普通未命中口。
        if not ent or force_miss:
            return _miss_and_populate(conn, project_id, key_digest, force_miss, rule, src)
        return _normal_hit(conn, project_id, key_digest, ent, src, rule)


def invalidate(project_id: int, entry_id: int | None = None, key_digest: str | None = None) -> dict:
    with db() as conn:
        if entry_id:
            conn.execute(
                "UPDATE cache_entries SET state='作废' WHERE id=? AND project_id=?",
                (entry_id, project_id),
            )
            target = f"id={entry_id}"
        elif key_digest:
            conn.execute(
                "UPDATE cache_entries SET state='作废' WHERE key_digest=? AND project_id=? AND state='有效'",
                (key_digest, project_id),
            )
            target = key_digest
        else:
            return {"结果": "失败", "说明": "缺目标"}
        conn.execute(
            "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
            (project_id, "作废", target, now()),
        )
        return {"结果": "完成", "目标": target}


def start_half(project_id: int, target: str) -> dict:
    with db() as conn:
        pol = row(conn.execute("SELECT * FROM policy WHERE id=1").fetchone())
        snap = f"max={pol['max_entries']};ttl={pol['ttl_min']}"
        cur = conn.execute(
            "INSERT INTO inflight(project_id, kind, target, state, policy_snap, at) VALUES (?,?,?,?,?,?)",
            (project_id, "半编", target, "进行中", snap, now()),
        )
        return {"结果": "已起", "半编ID": cur.lastrowid, "策钉快照": snap}


def finish_half(half_id: int, success: bool = True) -> dict:
    with db() as conn:
        h = row(conn.execute("SELECT * FROM inflight WHERE id=?", (half_id,)).fetchone())
        if not h or h["state"] != "进行中":
            return {"结果": "失败", "说明": "无进行中半编"}
        state = "成功" if success else "失败"
        conn.execute("UPDATE inflight SET state=? WHERE id=?", (state, half_id))
        if not success:
            conn.execute(
                "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
                (h["project_id"], "半编失败", h["target"], now()),
            )
            return {"结果": "完成", "半编态": state}
        project_id = h["project_id"]
        target = h["target"]
    decide = decide_hit(project_id, target, force_miss=True)
    return {"结果": "完成", "半编态": state, "收口": decide}


def list_inflight(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM inflight WHERE project_id=? ORDER BY id DESC LIMIT 20",
                (project_id,),
            ).fetchall()
        )


def list_events(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM events WHERE project_id=? ORDER BY id DESC LIMIT 50",
                (project_id,),
            ).fetchall()
        )


def get_verify(project_id: int) -> dict:
    with db() as conn:
        proj = row(
            conn.execute(
                "SELECT * FROM verify_proj WHERE project_id=? ORDER BY id DESC LIMIT 1",
                (project_id,),
            ).fetchone()
        )
        depth = conn.execute(
            "SELECT COUNT(*) AS c FROM cache_entries WHERE project_id=? AND state='有效'",
            (project_id,),
        ).fetchone()["c"]
        pol = row(conn.execute("SELECT * FROM policy WHERE id=1").fetchone())
        measured = f"有效{depth}条/上限{pol['max_entries']}"
        return {"投影": proj, "实测": measured, "深度": depth, "上限": pol["max_entries"]}


def set_verify(project_id: int, projection: str) -> dict:
    with db() as conn:
        conn.execute(
            "INSERT INTO verify_proj(project_id, kind, projection, at) VALUES (?,?,?,?)",
            (project_id, "缓存深度", projection, now()),
        )
        return get_verify(project_id)


def fingerprint_check(project_id: int, fingerprint: str) -> dict:
    with db() as conn:
        art = row(
            conn.execute(
                "SELECT * FROM artifacts WHERE project_id=? AND fingerprint=?",
                (project_id, fingerprint),
            ).fetchone()
        )
        cache = row(
            conn.execute(
                "SELECT * FROM cache_entries WHERE project_id=? AND artifact_fp=?",
                (project_id, fingerprint),
            ).fetchone()
        )
        ok = bool(art) and bool(cache) and cache.get("state") == "有效"
        return {
            "结果": "一致" if ok else "不一致",
            "产物": art,
            "缓存格": cache,
        }
