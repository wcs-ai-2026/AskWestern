SCRUM-45 Benchmark Coverage Investigation
Date: Dec 6, 2026

COVERAGE TESTING
The coverage_report.py script automates the coverage tests by perfomring the following operations:
    1. loads answerable questions from the benchmark
    2. extracts source URLs from collected document metadata
    3. identifies indexed sources and text chunks stored in ChromaDB
    4. normalizes URLs to account for the formatting differences
    5. executes the existing search function using top 5 results for each question
    6. determines whether the expected source is collected, indexed, and retrieved 
    7. exports the results into a CSV report

BASELINE RESULTS
    • Total benchmark questions: 50
    • Answerable question: 40
    • Intentionally unanswerable questions: 10
    • Collected HTML sources: 47
    • Indexed sources: 47
    • Indexed chunks: 1778
    • Expected source availability: 100%
    • Expected retrieval rate: 90%
    • Verified content coverage: 97.5%
    • Fully covered questions: 39
    • Questions requiring further review: 1
    • Missing answers: 0

IDENTIFIED ISSUES
Q009: The question is for social science academic adivising hours. While it provides an answer there is a discrepancy between the indexed source and the benchmark answer. The benchmarked answer includes the differing hours but does not specify which hours are for which weekday. 
    Source: ADV005_2

CONCLUSION
There were no missing answers within the current benchmarks's answerable questions, therefore no additional scraping or source collections is necessary. Overall, the current knowledge base has strong coverage of the avialble benchmark.