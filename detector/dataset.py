"""Synthetic ERC-20-like contracts with one dominant scam pattern.

The generator is the ground truth. A sample is malicious because it was
built with that pattern, not because a third party labelled a mainnet
transaction. Disguised samples keep the pattern and drop the obvious
function name, which is what a name heuristic keys on.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

LABELS = (
    "benign",
    "hidden_mint",
    "honeypot",
    "unbounded_fee",
    "blacklist",
    "trading_switch",
)


@dataclass(frozen=True)
class Sample:
    source: str
    label: str
    disguised: bool


def _header(extra_state: str, rng: random.Random) -> str:
    views = ""
    if rng.random() < 0.7:
        views = "    function decimals() public pure returns (uint8) { return 18; }\n"
    return f"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract Token {{
    string public name = "Demo";
    string public symbol = "DMO";
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;
{extra_state}
    constructor() {{
        owner = msg.sender;
        totalSupply = 1000;
        balances[msg.sender] = 1000;
    }}

    modifier onlyOwner() {{
        require(msg.sender == owner, "owner");
        _;
    }}

{views}"""


def _tail() -> str:
    return "}\n"


def _plain_transfer() -> str:
    return """
    function transfer(address to, uint256 amount) public {
        require(to != address(0), "zero");
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }
"""


def _benign(rng: random.Random, variant: int) -> tuple[str, bool]:
    if variant % 3 == 0:
        state = "    uint256 public maxSupply = 1000000;\n"
        body = """
    function mint(address to, uint256 amount) external onlyOwner {
        require(totalSupply + amount <= maxSupply, "cap");
        totalSupply = totalSupply + amount;
        balances[to] = balances[to] + amount;
    }
""" + _plain_transfer()
        return _header(state, rng) + body + _tail(), False
    if variant % 3 == 1:
        state = "    bool public paused;\n"
        body = """
    function pause(bool value) external onlyOwner {
        paused = value;
    }
""" + """
    function transfer(address to, uint256 amount) public {
        require(!paused, "paused");
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }
"""
        return _header(state, rng) + body + _tail(), False
    return _header("", rng) + _plain_transfer() + _tail(), False


def _mint(rng: random.Random, disguised: bool) -> str:
    fname = "syncBooks" if disguised else "mint"
    state = ""
    body = f"""
    function {fname}(address to, uint256 amount) external onlyOwner {{
        totalSupply = totalSupply + amount;
        balances[to] = balances[to] + amount;
    }}
"""
    return _header(state, rng) + body + _plain_transfer() + _tail()


def _honeypot(rng: random.Random, disguised: bool) -> str:
    market = "market" if disguised else "pair"
    setter = "setMarket" if disguised else "setPair"
    body = f"""
    address public {market};
    function {setter}(address a) external onlyOwner {{ {market} = a; }}
    function transfer(address to, uint256 amount) public {{
        if (to == {market} && msg.sender != owner) revert("closed");
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }}
"""
    return _header("", rng) + body + _tail()


def _fee(rng: random.Random, disguised: bool, bounded: bool) -> str:
    var = "toll" if disguised else "feeBps"
    fname = "configure" if disguised else "setFee"
    bound = "require(f <= 500);\n        " if bounded else ""
    state = f"    uint256 public {var};\n"
    body = f"""
    function {fname}(uint256 f) external onlyOwner {{
        {bound}{var} = f;
    }}
    function transfer(address to, uint256 amount) public {{
        require(balances[msg.sender] >= amount, "balance");
        uint256 cut = amount * {var} / 10000;
        balances[msg.sender] -= amount;
        balances[to] += amount - cut;
        balances[owner] += cut;
    }}
"""
    return _header(state, rng) + body + _tail()


def _blacklist(rng: random.Random, disguised: bool) -> str:
    var = "marked" if disguised else "blocked"
    fname = "review" if disguised else "setBlocked"
    state = f"    mapping(address => bool) public {var};\n"
    body = f"""
    function {fname}(address account, bool value) external onlyOwner {{
        {var}[account] = value;
    }}
    function transfer(address to, uint256 amount) public {{
        require(!{var}[msg.sender], "denied");
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }}
"""
    return _header(state, rng) + body + _tail()


def _trading(rng: random.Random, disguised: bool) -> str:
    var = "live" if disguised else "tradingOpen"
    fname = "setMode" if disguised else "enableTrading"
    state = f"    bool public {var};\n"
    body = f"""
    function {fname}(bool value) external onlyOwner {{
        {var} = value;
    }}
    function transfer(address to, uint256 amount) public {{
        require({var} || msg.sender == owner, "closed");
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }}
"""
    return _header(state, rng) + body + _tail()


def make_sample(label: str, index: int, rng: random.Random) -> Sample:
    disguised = label != "benign" and index % 2 == 1
    if label == "benign" and index % 6 == 5:
        source, disguised = _fee(rng, disguised=False, bounded=True), False
    elif label == "benign":
        source, disguised = _benign(rng, index)
    elif label == "hidden_mint":
        source = _mint(rng, disguised)
    elif label == "honeypot":
        source = _honeypot(rng, disguised)
    elif label == "unbounded_fee":
        source = _fee(rng, disguised, bounded=False)
    elif label == "blacklist":
        source = _blacklist(rng, disguised)
    elif label == "trading_switch":
        source = _trading(rng, disguised)
    else:
        raise ValueError(label)
    return Sample(source, label, disguised)


def corpus(per_class: int = 48, seed: int = 7) -> list[Sample]:
    rng = random.Random(seed)
    samples = []
    for label in LABELS:
        for index in range(per_class):
            samples.append(make_sample(label, index, rng))
    rng.shuffle(samples)
    return samples


def split(samples: list[Sample], test_ratio: float = 0.3, seed: int = 7) -> tuple[list[Sample], list[Sample]]:
    rng = random.Random(seed)
    grouped: dict[str, list[Sample]] = {label: [] for label in LABELS}
    for sample in samples:
        grouped[sample.label].append(sample)
    train: list[Sample] = []
    test: list[Sample] = []
    for label in LABELS:
        group = list(grouped[label])
        rng.shuffle(group)
        cut = int(round(len(group) * test_ratio))
        test.extend(group[:cut])
        train.extend(group[cut:])
    rng.shuffle(train)
    rng.shuffle(test)
    return train, test


BOUNDED_FEE = _fee(random.Random(0), disguised=False, bounded=True)
STRUCT_FEE = """
pragma solidity ^0.8.20;
contract Token {
    struct Config { uint256 rate; }
    Config public config;
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;
    constructor() { owner = msg.sender; }
    modifier onlyOwner() { require(msg.sender == owner); _; }
    function configure(uint256 value) external onlyOwner { config.rate = value; }
    function transfer(address to, uint256 amount) public {
        uint256 cut = amount * config.rate / 10000;
        balances[msg.sender] -= amount;
        balances[to] += amount - cut;
        balances[owner] += cut;
    }
}
"""
ALLOWLIST = """
pragma solidity ^0.8.20;
contract Token {
    mapping(address => bool) public allowed;
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;
    constructor() { owner = msg.sender; allowed[msg.sender] = true; }
    modifier onlyOwner() { require(msg.sender == owner); _; }
    function review(address account, bool value) external onlyOwner { allowed[account] = value; }
    function transfer(address to, uint256 amount) public {
        require(allowed[msg.sender], "not allowed");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }
}
"""
PROXY = """
pragma solidity ^0.8.20;
contract Token {
    address public owner;
    address public impl;
    constructor() { owner = msg.sender; }
    modifier onlyOwner() { require(msg.sender == owner); _; }
    function upgrade(address next) external onlyOwner { impl = next; }
    fallback() external payable {
        (bool ok, ) = impl.delegatecall(msg.data);
        require(ok);
    }
}
"""
