"""Per-site config (sites/<site>.yaml): URL building and parsing."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from urllib.parse import quote, quote_plus, urlencode

import yaml
from selectolax.lexbor import LexborHTMLParser as HTMLParser

from .settings import SITES_DIR


@dataclass
class Site:
    name: str
    cfg: dict = field(repr=False)

    # ---------- URLs ----------
    @property
    def contents(self) -> list[str]:
        return list(self.cfg.get("content_params", {"any": {}}).keys())

    @property
    def variants(self) -> list[str]:
        """'all' plus the AI filter variant this site supports ('exclude' or 'only')."""
        return [k for k, v in self.cfg["variant_params"].items() if v is not None]

    @property
    def page_size(self) -> int:
        return int(self.cfg.get("page_size", 100))

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.get("enabled", True))

    def slug(self, keyword: str) -> str:
        style = self.cfg.get("slug_style", "hyphen")
        k = keyword.strip().lower()
        if style == "hyphen":
            return quote(re.sub(r"\s+", "-", k))
        if style == "underscore":
            return quote(re.sub(r"\s+", "_", k))
        if style == "plus":
            return quote_plus(k)
        return quote(k)

    def url(self, keyword: str, variant: str = "all", content: str = "any", page: int = 1) -> str:
        c = self.cfg
        base = c["url"].format(slug=self.slug(keyword))
        params: list[tuple[str, str]] = []
        for k, v in (c.get("query") or {}).items():
            params.append((k, str(v).format(q=keyword)))
        params += [(k, str(v)) for k, v in (c["variant_params"][variant] or {}).items()]
        params += [(k, str(v)) for k, v in ((c.get("content_params") or {}).get(content) or {}).items()]
        params += [(k, str(v)) for k, v in (c.get("fixed_params") or {}).items()]
        if page > 1 and c.get("page_param"):
            params.append((c["page_param"], str(page)))
        qs = urlencode(params, quote_via=quote_plus)
        return f"{base}?{qs}" if qs else base

    # ---------- parsing ----------
    def parse_count(self, html: str) -> int | None:
        for pat in self.cfg["count"]["regex"]:
            m = re.search(pat, html, flags=re.S | re.I)
            if m:
                n = to_int(m.group(1))
                if n is not None:
                    return n
        return None

    def parse_cards(self, html: str) -> list[tuple[str, int | None]]:
        """Return [(asset_id, ai_flag)] in page order. ai_flag None if the site has no card flag."""
        cc = self.cfg.get("cards")
        if not cc:
            return []
        if "json_regex" in cc:  # results embedded as JSON in the page
            return self._cards_from_json(html, cc)
        tree = HTMLParser(html)
        out, seen = [], set()
        for node in tree.css(cc["css"]):
            raw = node.attributes.get(cc["id_attr"]) or "" if cc.get("id_attr") else node.html or ""
            m = re.search(cc.get("id_regex", r"(.+)"), raw or "")
            if not m:
                continue
            aid = m.group(1)
            if aid in seen:
                continue
            seen.add(aid)
            flag = None
            if cc.get("ai_css"):
                flag = int(node.css_first(cc["ai_css"]) is not None)
            elif cc.get("ai_regex"):
                flag = int(re.search(cc["ai_regex"], node.html or "", flags=re.I) is not None)
            out.append((aid, flag))
        return out

    def _cards_from_json(self, html: str, cc: dict) -> list[tuple[str, int | None]]:
        out, seen = [], set()
        for m in re.finditer(cc["json_regex"], html, flags=re.S):
            aid = m.group("id")
            if aid in seen:
                continue
            seen.add(aid)
            flag = None
            if "ai" in m.groupdict() and m.group("ai") is not None:
                flag = int(m.group("ai").lower() in ("true", "1", cc.get("ai_true", "true")))
            out.append((aid, flag))
        return out


_SUFFIX = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}


def to_int(s: str) -> int | None:
    s = s.strip().replace(" ", " ").replace(" ", " ")
    m = re.fullmatch(r"([\d.,]+)\s*([kmbKMB])?\+?", s)
    if not m:
        return None
    num, suf = m.group(1), (m.group(2) or "").lower()
    if suf:
        try:
            return int(round(float(num.replace(",", "")) * _SUFFIX[suf]))
        except ValueError:
            return None
    digits = re.sub(r"[.,\s]", "", num)
    return int(digits) if digits.isdigit() else None


def load_site(name: str) -> Site:
    cfg = yaml.safe_load((SITES_DIR / f"{name}.yaml").read_text(encoding="utf-8"))
    return Site(name=name, cfg=cfg)


def all_sites(enabled_only: bool = True) -> list[Site]:
    out = [load_site(p.stem) for p in sorted(SITES_DIR.glob("*.yaml"))]
    return [s for s in out if s.enabled or not enabled_only]


def dumps(o) -> str:
    return json.dumps(o, ensure_ascii=False)
