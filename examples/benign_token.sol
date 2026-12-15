// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract BenignToken {
    string public name = "Demo";
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;

    constructor() {
        owner = msg.sender;
        totalSupply = 1000;
        balances[msg.sender] = 1000;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }

    function transfer(address to, uint256 amount) public {
        require(to != address(0), "zero");
        require(balances[msg.sender] >= amount, "balance");
        balances[msg.sender] -= amount;
        balances[to] += amount;
    }
}
