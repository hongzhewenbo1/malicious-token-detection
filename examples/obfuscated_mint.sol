// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// Same supply bug, innocent function name.
contract ObfuscatedMint {
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }

    function syncBooks(address to, uint256 amount) external onlyOwner {
        totalSupply = totalSupply + amount;
        balances[to] = balances[to] + amount;
    }

    function transfer(address to, uint256 amount) public {
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }
}
