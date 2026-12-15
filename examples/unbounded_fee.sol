// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract UnboundedFee {
    uint256 public totalSupply;
    mapping(address => uint256) public balances;
    address public owner;
    uint256 public feeBps;

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }

    function setFee(uint256 f) external onlyOwner {
        feeBps = f;
    }

    function transfer(address to, uint256 amount) public {
        require(balances[msg.sender] >= amount, "balance");
        uint256 cut = amount * feeBps / 10000;
        balances[msg.sender] -= amount;
        balances[to] += amount - cut;
        balances[owner] += cut;
    }
}
