// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// The rate is a struct field. The extractor does not follow it.
contract StructFee {
    struct Config { uint256 rate; }
    Config public config;
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;

    constructor() { owner = msg.sender; }

    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }

    function configure(uint256 value) external onlyOwner {
        config.rate = value;
    }

    function transfer(address to, uint256 amount) public {
        uint256 cut = amount * config.rate / 10000;
        balances[msg.sender] -= amount;
        balances[to] += amount - cut;
        balances[owner] += cut;
    }
}
