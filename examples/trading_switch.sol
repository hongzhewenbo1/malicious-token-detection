// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract TradingSwitch {
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;
    bool public tradingOpen;

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }

    function enableTrading(bool value) external onlyOwner {
        tradingOpen = value;
    }

    function transfer(address to, uint256 amount) public {
        require(tradingOpen || msg.sender == owner, "closed");
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }
}
