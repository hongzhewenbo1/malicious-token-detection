// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract BlacklistToken {
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;
    mapping(address => bool) public blocked;

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }

    function setBlocked(address account, bool value) external onlyOwner {
        blocked[account] = value;
    }

    function transfer(address to, uint256 amount) public {
        require(!blocked[msg.sender], "denied");
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }
}
