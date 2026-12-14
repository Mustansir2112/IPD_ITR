# Worked examples for FY 2024–25, AY 2025–26

Use `python -m pytest tests/scenarios -v` to run deterministic scenario checks. Use `python -m scripts.demo_scenarios` for the terminal walkthrough. Both exercise Python calculation code directly. The HTTP integration suite and Playwright browser suite additionally exercise document ingestion, checkpoints, real interrupts and exports. [Test report](../../docs/testing/TEST_REPORT.md)

| Synthetic facts | Independent arithmetic under the new regime |
|---|---|
| Gross salary ₹15 lakh, standard deduction ₹75,000 | At ₹14.25 lakh, slab tax is ₹20,000 + ₹30,000 + ₹30,000 + ₹45,000. With 4% cess, liability is ₹1,30,000. ₹1,10,000 salary TDS leaves ₹20,000 payable. |
| Trader, ₹68 lakh qualifying digital receipts and ₹4 lakh cash, opts into 44AD | 6% × ₹68 lakh + 8% × ₹4 lakh = ₹4.40 lakh income. The ordinary-income rebate brings liability to zero. |
| Same trader, declines and reports actual net profit of ₹18 lakh | Slab tax is ₹2,30,000. With cess, liability is ₹2,39,200. |
| Eligible professional, ₹40 lakh receipts, chooses 44ADA | ₹20 lakh deemed income yields ₹2,90,000 before cess and ₹3,01,600 after cess. |
| Same professional also earns ₹15 lakh salary | ₹20 lakh + ₹15 lakh − ₹75,000 = ₹34.25 lakh. Slab tax is ₹7,17,500 and liability is ₹7,46,200. |

The fixture documents are synthetic. The browser examples use the values in the presentation guide. The richer deduction and capital-gains examples in this directory use separate in-memory inputs. Follow [supported rules](../../docs/tax/SUPPORTED_RULES.md) for sources and eligibility assumptions.
