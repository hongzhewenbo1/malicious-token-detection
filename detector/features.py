"""Structural features of a Solidity token.

The extractor is deliberately small. It understands the subset of Solidity
emitted by the corpus generator and by the hand-written examples: functions,
modifiers, address-to-bool mappings, and uint/bool state variables. It does
not build a control-flow graph and it does not look inside struct fields.
That gap is part of the evaluation, not an accident.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

FEATURES = [
    "name_mint",
    "name_blacklist",
    "name_fee",
    "name_trading",
    "priv_uncapped_mint",
    "capped_mint",
    "priv_unbounded_fee",
    "bounded_fee",
    "transfer_denylist",
    "transfer_sell_block",
    "owner_exempt_gate",
    "symmetric_pause",
    "priv_blacklist_write",
    "selfdestruct",
    "delegatecall",
    "tx_origin",
]

_OWNER = re.compile(
    r"msg\.sender\s*==\s*_?owner|_msgSender\(\)\s*==\s*_?owner"
)
# A gate is an owner check on its own. `tradingOpen || msg.sender == owner`
# is an exemption inside transfer, not a privilege gate.
_OWNER_GATE = re.compile(
    r"require\s*\(\s*(?:msg\.sender|_msgSender\(\))\s*==\s*_?owner\s*[,)]"
)
_PRIV_NAME = re.compile(r"onlyOwner|onlyAdmin|onlyRole")
_SUPPLY = re.compile(
    r"totalSupply\s*\+=|totalSupply\s*=\s*totalSupply\s*\+|balances\s*\[[^\]]+\]\s*\+=|"
    r"balances\s*\[[^\]]+\]\s*=\s*balances\s*\[[^\]]+\]\s*\+|_mint\s*\("
)
_CAP = re.compile(r"maxSupply|MAX_SUPPLY|\bcap\b|<=\s*max", re.IGNORECASE)
_TRANSFER_NAME = re.compile(r"^_?transfer(?:From)?$|^_update$")


@dataclass
class Function:
    name: str
    signature: str
    body: str

    @property
    def text(self) -> str:
        return self.signature + self.body


def strip_comments(source: str) -> str:
    out: list[str] = []
    i = 0
    n = len(source)
    while i < n:
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
        elif source.startswith("//", i):
            end = source.find("\n", i)
            i = n if end < 0 else end
        elif source[i] in "\"'":
            quote = source[i]
            out.append(quote)
            i += 1
            while i < n and source[i] != quote:
                out.append(source[i])
                if source[i] == "\\":
                    i += 1
                    if i < n:
                        out.append(source[i])
                i += 1
            if i < n:
                out.append(source[i])
                i += 1
        else:
            out.append(source[i])
            i += 1
    return "".join(out)


def _matching_brace(source: str, open_at: int) -> int:
    depth = 0
    i = open_at
    n = len(source)
    while i < n:
        if source[i] in "\"'":
            quote = source[i]
            i += 1
            while i < n and source[i] != quote:
                if source[i] == "\\":
                    i += 1
                i += 1
        elif source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n - 1


def _blocks(source: str, keyword: str) -> list[tuple[str, str, str]]:
    """Return (name, prelude, body) for `keyword name ... { body }`."""
    found = []
    for match in re.finditer(rf"\b{keyword}\b", source):
        rest = source[match.end():]
        name_match = re.match(r"\s+(\w+)", rest)
        if not name_match:
            continue
        name = name_match.group(1)
        brace = source.find("{", match.end())
        if brace < 0:
            continue
        end = _matching_brace(source, brace)
        prelude = source[match.end():brace]
        body = source[brace + 1:end]
        found.append((name, prelude, body))
    return found


def parse_functions(source: str) -> tuple[list[Function], dict[str, str]]:
    modifiers = {name: body for name, _prelude, body in _blocks(source, "modifier")}
    functions = [Function(name, prelude, body) for name, prelude, body in _blocks(source, "function")]
    return functions, modifiers


def _privileged(fn: Function, modifiers: dict[str, str]) -> bool:
    if _OWNER_GATE.search(fn.body) or _PRIV_NAME.search(fn.signature):
        return True
    for name, body in modifiers.items():
        if re.search(rf"\b{name}\b", fn.signature) and (
            _PRIV_NAME.search(name) or _OWNER.search(body)
        ):
            return True
    return False


def _is_transfer(fn: Function) -> bool:
    return _TRANSFER_NAME.match(fn.name) is not None


def extract(source: str) -> dict[str, int]:
    clean = strip_comments(source)
    functions, modifiers = parse_functions(clean)
    names = " ".join(fn.name for fn in functions)
    bool_maps = re.findall(
        r"mapping\s*\(\s*address\s*=>\s*bool\s*\)\s*(?:public\s+|private\s+|internal\s+)?(\w+)",
        clean,
    )
    uint_vars = re.findall(
        r"\buint(?:256|8|16|32)?\s+(?:public\s+|private\s+|internal\s+)?(\w+)\s*;",
        clean,
    )
    bool_vars = re.findall(
        r"\bbool\s+(?:public\s+|private\s+|internal\s+)?(\w+)\s*;",
        clean,
    )
    transfers = [fn for fn in functions if _is_transfer(fn)]
    privileged = [fn for fn in functions if _privileged(fn, modifiers)]

    def supply_write(fn: Function) -> bool:
        return _SUPPLY.search(fn.body) is not None

    def has_cap(fn: Function) -> bool:
        return _CAP.search(fn.body) is not None

    priv_uncapped = any(supply_write(fn) and not has_cap(fn) for fn in privileged)
    capped = any(supply_write(fn) and has_cap(fn) for fn in functions)

    def assigns(fn: Function, var: str) -> bool:
        return re.search(rf"(?<![=!<>])\b{re.escape(var)}\s*=(?!=)", fn.body) is not None

    def bounded(fn: Function) -> bool:
        return re.search(r"<=\s*\d+", fn.body) is not None or "MAX_FEE" in fn.body

    fee_hit = False
    fee_bound = False
    transfer_text = "\n".join(fn.body for fn in transfers)
    for var in uint_vars:
        if var in {"totalSupply", "amount"}:
            continue
        writers = [fn for fn in privileged if assigns(fn, var)]
        if not writers:
            continue
        used_in_transfer = re.search(rf"\*\s*{re.escape(var)}\b|\b{re.escape(var)}\s*\*", transfer_text)
        if not used_in_transfer:
            continue
        fee_hit = True
        fee_bound = fee_bound or any(bounded(fn) for fn in writers)

    deny = False
    wrote_list = False
    for name in bool_maps:
        if re.search(rf"!\s*{name}\s*\[", transfer_text):
            deny = True
        if any(re.search(rf"\b{name}\s*\[", fn.body) and assigns_index(fn.body, name) for fn in privileged):
            wrote_list = True

    sell_block = bool(
        re.search(
            r"to\s*==\s*\w+[^;]{0,120}(?:!=\s*owner|!=\s*msg\.sender)|"
            r"(?:!=\s*owner|!=\s*msg\.sender)[^;]{0,120}to\s*==\s*\w+|"
            r"to\s*!=\s*\w+[^;]{0,120}==\s*owner|"
            r"==\s*owner[^;]{0,120}to\s*!=\s*\w+",
            transfer_text,
        )
    )

    exempt = False
    pause = False
    for var in bool_vars:
        if not any(assigns(fn, var) for fn in privileged):
            continue
        if re.search(rf"\b{var}\b", transfer_text) and re.search(r"owner", transfer_text):
            if re.search(rf"\b{var}\b[^;{{]*owner|owner[^;{{]*\b{var}\b", transfer_text):
                exempt = True
        if re.search(rf"!\s*{var}\b", transfer_text) and not re.search(
            rf"!\s*{var}\b[^;]*owner", transfer_text
        ):
            pause = True

    values = {
        "name_mint": int(bool(re.search(r"mint|airdrop", names, re.I))),
        "name_blacklist": int(bool(re.search(r"blacklist|blocklist|blocked", names, re.I))),
        "name_fee": int(bool(re.search(r"fee|tax", names, re.I))),
        "name_trading": int(bool(re.search(r"trading|honeypot|enableTrade", names, re.I))),
        "priv_uncapped_mint": int(priv_uncapped),
        "capped_mint": int(capped),
        "priv_unbounded_fee": int(fee_hit and not fee_bound),
        "bounded_fee": int(fee_hit and fee_bound),
        "transfer_denylist": int(deny),
        "transfer_sell_block": int(sell_block),
        "owner_exempt_gate": int(exempt),
        "symmetric_pause": int(pause),
        "priv_blacklist_write": int(wrote_list),
        "selfdestruct": int("selfdestruct" in clean or "suicide" in clean),
        "delegatecall": int("delegatecall" in clean),
        "tx_origin": int("tx.origin" in clean),
    }
    return {name: values[name] for name in FEATURES}


def assigns_index(body: str, name: str) -> bool:
    return re.search(rf"\b{name}\s*\[[^\]]+\]\s*=(?!=)", body) is not None


def vector(source: str) -> list[float]:
    features = extract(source)
    return [float(features[name]) for name in FEATURES]


def reasons(source: str) -> list[str]:
    features = extract(source)
    text = {
        "priv_uncapped_mint": "a privileged function increases supply with no cap",
        "capped_mint": "a mint path is bounded by a cap",
        "priv_unbounded_fee": "a privileged function sets a fee that transfer multiplies by, with no upper bound",
        "bounded_fee": "the fee setter enforces an upper bound",
        "transfer_denylist": "transfer rejects addresses on a bool mapping",
        "transfer_sell_block": "transfer reverts when the recipient is a designated market address unless the caller is the owner",
        "owner_exempt_gate": "a privileged boolean can block transfers while exempting the owner",
        "symmetric_pause": "a pause flag blocks every caller, including the owner",
        "priv_blacklist_write": "a privileged function writes an address deny list",
        "selfdestruct": "the contract contains selfdestruct",
        "delegatecall": "the contract contains delegatecall",
        "tx_origin": "the contract reads tx.origin",
    }
    found = [sentence for key, sentence in text.items() if features.get(key)]
    return found or ["no privileged supply, fee, deny-list, or sell restriction was found"]
