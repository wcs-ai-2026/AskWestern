import csv
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl
import chromadb
from src.askwestern.retrieve.search import search

#file paths
BASE_DIR = Path(__file__).resolve().parent
BENCHMARK_PATH = BASE_DIR / "eval" / "benchmark.jsonl"
RAW_DIR = BASE_DIR / "data" / "raw"
DB_PATH = BASE_DIR / "chroma_db"

def normalize_url(url):
#makes source urls easier to compare
    parts = urlsplit(url.strip())
    host = parts.netloc.lower()

    if host.startswith("www."):
        host = host[4:]

    path = parts.path.strip("/")
    query = tuple(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    return host, path, query

def load_benchmark():
#only loads the answerable questions from the benchmark
    questions = []

    with open(BENCHMARK_PATH, encoding="utf-8") as file:
        for l in file:
            if l.strip():
                q = json.loads(l)

                if q["type"] == "answerable":
                    questions.append(q)

    return questions

def load_collected_sources():
#find collected html pages with source metadata
    sources = set()

    for path in RAW_DIR.rglob("*.json"):
        if not path.with_suffix(".html").exists():
            continue

        with open(path, encoding="utf-8") as file:
            metadata = json.load(file)

        url = metadata.get("source_url")

        if url:
            sources.add(normalize_url(url))
    return sources

def load_indexed_sources():
#find all sources/text chunks in chromadb
    if not (DB_PATH / "chroma.sqlite3").exists():
        raise SystemExit("build the index first")

    client = chromadb.PersistentClient(path=str(DB_PATH))
    collection = client.get_collection(name="askwestern")
    if collection.count() == 0:
        raise SystemExit("The search index is empty")

    records = collection.get(include=["documents", "metadatas"])
    sources = {}

    for chunk_id, text, metadata in zip(records["ids"], records["documents"], records["metadatas"]):        
        url = metadata.get("source_url")
        if url: 
            key = normalize_url(url)
            sources.setdefault(key, []).append(f"[{chunk_id}] {text}")
    return sources

def main():
    parser = argparse.ArgumentParser(
        description="Check benchmark data coverage"
    )

    parser.add_argument(
        "--output",
        default="coverage_baseline.csv",
        help="Output CSV filename"
    )

    args = parser.parse_args()
    output_path = BASE_DIR / args.output

    questions = load_benchmark()
    collected = load_collected_sources()
    indexed = load_indexed_sources()

    results = []

    print("Benchmark Coverage Check")
    print("------------------------")
    print("Answerable Questions:", len(questions))
    print("Unique Collected URLs:", len(collected))
    print("Unique Indexed URLs:", len(indexed))
    print()

    for q in questions:
        expected_url = normalize_url(q["expected_source_url"])
        source_collected = expected_url in collected
        source_indexed = expected_url in indexed

        #use the search function
        chunks = search(q["question"], k=5)

        source_retrieved = any(normalize_url(c["source_url"]) == expected_url for c in chunks)
        if not source_collected and not source_indexed:
            status = "EXPECTED_SOURCE_MISSING"
        elif not source_indexed:
            status = "EXPECTED_SOURCE_NOT_INDEXED"
        elif not chunks:
            status = "SEARCH_EMPTY"
        elif not source_retrieved:
            status = "EXPECTED_SOURCE_NOT_RETRIEVED"
        else:
            status = "EXPECTED_SOURCE_RETRIEVED"

        retrieved_text = "\n\n".join(f"[{c['chunk_id']}] " f"{c['source_url']}\n" f"{c['text']}" for c in chunks)
        results.append({
            "id": q["id"],
            "category": q["category"],
            "question": q["question"],
            "expected_answer": q["expected_answer"],
            "expected_source_url": q["expected_source_url"],
            "source_collected": source_collected,
            "source_indexed": source_indexed,
            "source_retrieved": source_retrieved,
            "retrieval_count": len(chunks),
            "initial_status": status,
            "retrieved_evidence": retrieved_text,
            "expected_source_evidence": "\n\n".join(
                indexed.get(expected_url, [])
            ),
            "final_coverage": "NEEDS_REVIEW",
            "notes": ""
        })

        print(f"{q['id']}: {status}")

    #save the results without overwrinting the baseline
    with open(output_path, "x", newline="", encoding="utf-8") as file:        
        writer = csv.DictWriter(file, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print("\nSummary")
    print("----------------------")
    print("Questions checked:", len(results))

    statuses = sorted({row["initial_status"] for row in results})
    for status in statuses:
        count = sum(
            row["initial_status"] == status
            for row in results
        )
        print(f"{status}: {count}") 

    print("\nReport saved to:", output_path)


if __name__ == "__main__":
    main()


