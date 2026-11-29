#!/usr/bin/env python3
"""
本地手动运行：python3 build.py
同时生成：
  Grok.list  / Grok.yaml   — blackmatrix7/Twitter QX 列表 + xAI 独有域名
  OpenAI.yaml              — blackmatrix7/OpenAI Clash 列表，去除 IP-ASN 行，追加 ChatGPT 语音服务器 IP
  Anthropic.list / Anthropic.yaml — blackmatrix7/Claude + Claude host supplements
"""
import json
import urllib.request

# ── 源地址 ────────────────────────────────────────────────────────────────────
TWITTER_QX_URL = (
    "https://raw.githubusercontent.com/blackmatrix7/"
    "ios_rule_script/master/rule/QuantumultX/Twitter/Twitter.list"
)
OPENAI_CLASH_URL = (
    "https://raw.githubusercontent.com/blackmatrix7/"
    "ios_rule_script/master/rule/Clash/OpenAI/OpenAI.yaml"
)
# OpenAI 官方公布的 ChatGPT 语音服务器 IP（UDP 3478 直连 IP，没有域名，域名规则匹配不到）
OPENAI_VOICE_URL = "https://openai.com/chatgpt-voice.json"
CLAUDE_QX_URL = (
    "https://raw.githubusercontent.com/blackmatrix7/"
    "ios_rule_script/master/rule/QuantumultX/Claude/Claude.list"
)

# ── xAI 独有域名（Twitter.list 里没有的）─────────────────────────────────────
GROK_EXTRA_QX = [
    "HOST-SUFFIX,grok.com",
    "HOST-SUFFIX,x.ai",
]

# ── Anthropic 独有域名（blackmatrix7/Claude.list 里缺失的）───────────────────
ANTHROPIC_EXTRA_QX = [
    "HOST-SUFFIX,claude.com",
    "HOST-SUFFIX,claude.app",
    "HOST-SUFFIX,claudeusercontent.com",
    "HOST-SUFFIX,claudemcpcontent.com",
]

# ── 工具函数 ──────────────────────────────────────────────────────────────────
def qx_to_clash(line):
    """QX 规则格式 → Clash 规则格式"""
    if line.startswith("HOST-SUFFIX,"):
        return "DOMAIN-SUFFIX," + line[len("HOST-SUFFIX,"):]
    if line.startswith("HOST,"):
        return "DOMAIN," + line[len("HOST,"):]
    if line.startswith("HOST-KEYWORD,"):
        return "DOMAIN-KEYWORD," + line[len("HOST-KEYWORD,"):]
    if line.startswith(("IP-CIDR,", "IP-CIDR6,")):
        return line + ",no-resolve"
    return line

def strip_policy(line):
    """去掉 QX 条目末尾的策略名：HOST-SUFFIX,foo,Twitter → HOST-SUFFIX,foo"""
    parts = line.split(",")
    return ",".join(parts[:2]) if len(parts) >= 3 else line

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 proxy-rules-sync"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode().splitlines()

VOICE_MARK = "# --- ChatGPT Voice IPs"

def openai_voice_rules():
    """chatgpt-voice.json → IP-CIDR 规则；下载/解析失败时沿用现有 OpenAI.yaml 里的旧列表"""
    try:
        data = json.loads("\n".join(fetch(OPENAI_VOICE_URL)))
        rules = []
        for p in data["prefixes"]:
            if "ipv4Prefix" in p:
                rules.append(f"IP-CIDR,{p['ipv4Prefix']},no-resolve")
            elif "ipv6Prefix" in p:
                rules.append(f"IP-CIDR6,{p['ipv6Prefix']},no-resolve")
        if len(rules) < 10:
            raise ValueError(f"only {len(rules)} prefixes")
        return sorted(set(rules)), data.get("creationTime", "")
    except Exception as e:
        print(f"WARN voice list fetch failed ({e}), keeping previous list")
        old, in_voice = [], False
        try:
            for line in open("OpenAI.yaml"):
                if line.startswith(VOICE_MARK):
                    in_voice = True
                    continue
                if in_voice and line.strip().startswith("- "):
                    old.append(line.strip()[2:])
        except FileNotFoundError:
            pass
        return old, "previous"

# ── 生成 Grok.list（QX）和 Grok.yaml（Clash）────────────────────────────────
def build_grok():
    twitter_lines = fetch(TWITTER_QX_URL)

    seen = set()
    qx_output = []

    for line in GROK_EXTRA_QX:
        key = line.upper()
        if key not in seen:
            seen.add(key)
            qx_output.append(line)

    for raw in twitter_lines:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        line = strip_policy(stripped)
        key = line.upper()
        if key not in seen:
            seen.add(key)
            qx_output.append(line)

    with open("Grok.list", "w") as f:
        f.write("\n".join(qx_output) + "\n")

    clash_rules = [
        "  - " + qx_to_clash(l)
        for l in qx_output
        if l and not l.startswith("#")
    ]
    clash_output = [
        "# Grok.yaml — Auto-generated, do not edit manually",
        "# Source: blackmatrix7/Twitter + xAI domains",
        "# Updated by GitHub Actions",
        "payload:",
    ] + clash_rules

    with open("Grok.yaml", "w") as f:
        f.write("\n".join(clash_output) + "\n")

    print(f"Grok  — QX: {len(seen)} rules, Clash: {len(clash_rules)} rules")

# ── 生成 OpenAI.yaml（Clash，去除 IP-ASN）───────────────────────────────────
def build_openai():
    lines = fetch(OPENAI_CLASH_URL)

    output = [
        "# OpenAI.yaml — Auto-generated, do not edit manually",
        "# Source: blackmatrix7/OpenAI (IP-ASN lines removed for CFW compatibility)",
        "# Updated by GitHub Actions",
        "payload:",
    ]

    skipped = 0
    kept = 0
    in_payload = False

    for line in lines:
        stripped = line.strip()
        if stripped == "payload:":
            in_payload = True
            continue
        if not in_payload:
            continue
        if not stripped or stripped.startswith("#"):
            continue
        # 去掉 "  - " 前缀后判断
        rule = stripped.lstrip("- ").strip()
        if rule.startswith("IP-ASN,"):
            skipped += 1
            continue
        output.append("  - " + rule)
        kept += 1

    voice, voice_ver = openai_voice_rules()
    if voice:
        output.append(f"{VOICE_MARK} (source: {OPENAI_VOICE_URL}) ---")
        output += ["  - " + r for r in voice]

    with open("OpenAI.yaml", "w") as f:
        f.write("\n".join(output) + "\n")

    print(f"OpenAI — kept: {kept} rules, removed IP-ASN: {skipped}, voice IPs: {len(voice)}")

# ── 生成 Anthropic.list（QX）和 Anthropic.yaml（Clash）──────────────────────
def build_anthropic():
    claude_lines = fetch(CLAUDE_QX_URL)

    seen = set()
    qx_output = []

    for line in ANTHROPIC_EXTRA_QX:
        key = line.upper()
        if key not in seen:
            seen.add(key)
            qx_output.append(line)

    for raw in claude_lines:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        line = strip_policy(stripped)
        key = line.upper()
        if key not in seen:
            seen.add(key)
            qx_output.append(line)

    with open("Anthropic.list", "w") as f:
        f.write("\n".join(qx_output) + "\n")

    clash_rules = [
        "  - " + qx_to_clash(l)
        for l in qx_output
        if l and not l.startswith("#")
    ]
    clash_output = [
        "# Anthropic.yaml — Auto-generated, do not edit manually",
        "# Source: blackmatrix7/Claude + Claude host supplements",
        "# Updated by GitHub Actions",
        "payload:",
    ] + clash_rules

    with open("Anthropic.yaml", "w") as f:
        f.write("\n".join(clash_output) + "\n")

    print(f"Anthropic — QX: {len(seen)} rules, Clash: {len(clash_rules)} rules")


# ── 主入口 ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    build_grok()
    build_openai()
    build_anthropic()
