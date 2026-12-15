// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract Honeypot {
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;
    address public pair;

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }

    function setPair(address a) external onlyOwner {
        pair = a;
    }

    function transfer(address to, uint256 amount) public {
        if (to == pair && msg.sender != owner) revert("closed");
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }
}
