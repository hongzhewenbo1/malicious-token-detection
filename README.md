# Detecting Malicious Token Contracts

Many crypto-token scams are not bugs: the contract does exactly what it says, for example the owner can mint without a cap, raise fees without limit, or block buyers from selling. This seminar project reviews how such contracts are detected (including AI and LLM-based auditing) and compares three simple detectors on Solidity source code.

> Seminar project at TU Berlin (2025), written alone. The code and the report were reorganised and cleaned up in 2026, which is why the commit history starts then.

📄 Full report (10 pages): [final-report.pdf](final-report.pdf)

## Three detectors

1. **Name heuristic**: looks only at function names (e.g. `mint`, `setFee`).
2. **Structural rules**: look for privileged writes to supply, fees, deny-lists and transfer conditions, regardless of names.
3. **Logistic regression**: a multinomial model trained only on the structural features.

## Results

The corpus is generated with a fixed seed (204 training and 84 test contracts, 38 of them disguised scams whose admin function has an innocent name).

| Detector | Accuracy | Macro F1 | Recall on disguised scams |
|---|---|---|---|
| Name heuristic | 48.8% | 53.9% | 0% |
| Structural rules | 100% | 100% | 100% |
| Logistic regression | 100% | 100% | 100% |

**The 100% is not a real-world result.** The labels come from the same patterns the generator uses, so it only shows that the structural features recover them. Contracts written outside the generator show the limits:

- a fee stored in a struct field is missed by both structural detectors (`examples/struct_fee.sol`);
- an allow-list is missed by the rules and caught by the model for a fragile reason;
- an upgradeable proxy is invisible, because `delegatecall` never appears in training.

The report also summarises recent work on LLM-based auditing and argues that it extends coverage but does not replace manual audits.

## Run it

Python 3.10 or newer, standard library only.

```bash
python3 -m unittest discover -s tests -v
python3 -m detector evaluate                       # rewrites report/generated/
python3 -m detector scan examples/honeypot.sol
python3 -m detector scan examples/obfuscated_mint.sol
make report                                        # rebuilds final-report.pdf (needs LaTeX)
```

`examples/` contains a benign token and one contract per scam pattern: hidden mint, renamed mint, honeypot, unbounded fee, blacklist, trading switch, and the struct fee that the detectors miss.

## Layout

| Path | Content |
|---|---|
| `detector/dataset.py` | Seeded generator for benign and malicious contracts |
| `detector/features.py` | Name and structural feature extraction from Solidity source |
| `detector/model.py` | Rule set and logistic regression |
| `detector/evaluate.py` | Evaluation that feeds the tables of the report |
| `examples/` | Hand-written Solidity contracts |
| `report/` | LaTeX source of the report |
