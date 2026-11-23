# Phase 3 — Comparison Writeup

Copy this file to `submission/phase3_comparison.md`, fill in every answer slot, and commit it:

```bash
cp phase-3-mapreduce-spark/comparison_template.md submission/phase3_comparison.md
```

**How to fill it in.** Each answer sits between a pair of `<!--answer:...-->` markers. Replace
the `TODO` line with your answer — **leave the markers themselves untouched**, they are how the
grader finds your answers. Anything you write outside the markers is ignored, so add extra
prose, tables or images freely.

Numbers in section 1 must **match `submission/phase3_report.json`** — copy them across, do not
retype from memory; they are checked against it.

---

## 1. Facts from your runs

Numbers only (e.g. `12`, `20.3`, `0.041`).

| | Value |
|---|---|
| Map tasks in the cloud job (`mapreduce.num_splits`) | <!--answer:num_map_tasks-->12<!--/answer--> |
| Reduce tasks in the cloud job (`mapreduce.num_reducers`) | <!--answer:num_reduce_tasks-->4<!--/answer--> |
| Cloud MapReduce wall time, seconds (`mapreduce.cloud_elapsed_s`) | <!--answer:cloud_elapsed_s-->35.8<!--/answer--> |
| Local single-process wall time, seconds (`mapreduce.local_elapsed_s`) | <!--answer:local_elapsed_s-->0.018<!--/answer--> |
| Spark wall time for the `collect`, seconds (`tfidf.spark_elapsed_s`) | <!--answer:spark_elapsed_s-->4.6<!--/answer--> |
| Number of **stages** in the Spark job (read off notebook 2b / 3a) | <!--answer:num_stages-->4<!--/answer--> |
| Task **retries** you counted in your `--chaos` run (0 if none happened) | <!--answer:chaos_retries-->9<!--/answer--> |

**Explain the timings.** The three wall times above cover the same 60 documents, but not the
same job: the single-process run and the cloud MapReduce are *the same word count*; Spark's
time is for *TF-IDF*, which is more work (two `reduceByKey`s and a `join`). Rank the three and
explain what each is spending its time on. Say which comparison is like-for-like, and what the
Spark number — a heavier job, on one machine — tells you about where the cloud job's time goes.
(~80 words)

<!--answer:timing_explanation-->
From fastest to slowest: local single-process word count (0.018 s) < Spark TF-IDF (4.6 s) < cloud MapReduce word count (35.8 s). The like-for-like comparison is local vs. cloud MapReduce, since both compute identical word counts; local runs in RAM in 18 ms, whereas cloud MapReduce spends almost all 35.8 s on control-plane orchestration, HTTP/OIDC cold starts, GCS shuffle I/O (64 intermediate objects), and chaos backoff. Spark performs heavier multi-stage TF-IDF work in 4.6 s because in-memory shuffles on a single JVM avoid network and object-store latency.
<!--/answer-->

**What the counts tell you.** From your stage count: how many shuffles did the Spark job have,
and which operations in `spark_tfidf.py` caused them? From your retry count: roughly what
fraction of the 16 task attempts was retried, and is that what `--chaos 0.3` should produce?
(~50 words)

<!--answer:counts_interpretation-->
Four stages correspond to three shuffle boundaries (num_stages - 1), triggered by reduceByKey in term_freq (Stage 0→1), reduceByKey in doc_freq (Stage 1→2), and join in build_tfidf_rdd (Stage 2→3). In the chaos run, 9 retries occurred across 16 logical tasks (9/25 = 36% of all 25 attempts, or 9/16 ≈ 56% of tasks), matching the expected p / (1 - p) = 0.3 / 0.7 ≈ 43% retry rate for --chaos 0.3.
<!--/answer-->

---

## 2. Spark: transformations, actions, lineage

**Transformations vs actions.** Go through `spark_tfidf.py` and the notebook's Spark cells.
Name each RDD operation and say whether it is a transformation or an action. What happened
when you ran `build_tfidf_rdd` — and what happened when you ran `collect`? (~60 words)

<!--answer:transformations_vs_actions-->
In spark_tfidf.py and the notebook, parallelize, flatMap, reduceByKey (in term_freq and doc_freq), map (reshaping tf and to_row), and join are all lazy transformations; collect is the sole action. Calling build_tfidf_rdd performed zero computation—it only constructed the logical DAG (toDebugString). Calling collect materialized the DAG, triggering Spark to schedule the 4 stages (12 tasks) and return the 5,975 rows.
<!--/answer-->

**Lineage and recovery.** Using the lineage you printed in 2b and the timeline in 3a: if the
worker holding one output partition of the *first* `reduceByKey` died, what would Spark have
to recompute, and what could it reuse? Name the stage or shuffle boundary where the recovery
starts. (~50 words)

<!--answer:lineage_recovery-->
Spark would recompute only the missing partition from Stage 0 (reading ParallelCollectionRDD[0], running flatMap, and re-shuffling across the ShuffledRDD[3] boundary from term_freq's reduceByKey), plus any downstream Stage 1/2 tasks that depended on that lost partition. Spark reuses all surviving map outputs and unaffected partitions already persisted in shuffle files from Stages 0 and 1.
<!--/answer-->

---

## 3. Your cloud MapReduce, mapped onto Hadoop

Name the GCP service or file that played each role (one line each):

- **JobTracker** (schedules tasks, waits for the map phase, retries failures):
  <!--answer:role_jobtracker-->Cloud Workflows (workflow.yaml / mr-wordcount)<!--/answer-->
- **Workers** (run your map and reduce code):
  <!--answer:role_workers-->Cloud Run functions (main.py / mr-worker)<!--/answer-->
- **HDFS** (holds inputs, shuffle files, outputs):
  <!--answer:role_hdfs-->Google Cloud Storage (gs://clouds-lab-512716-eurecomgpt)<!--/answer-->
- **Partitioner** (decides which reducer owns a key):
  <!--answer:role_partitioner-->partition() in mapreduce.py (zlib.crc32(word) % num_reducers)<!--/answer-->

**The barrier.** There is no explicit "wait for all mappers" step in `workflow.yaml`. Where,
exactly, is the barrier between the map and reduce phases — which construct provides it?
(~30 words)

<!--answer:barrier_location-->
The parallel: block of the map_phase step provides the implicit barrier: Cloud Workflows blocks until every concurrent for branch finishes before advancing sequentially to reduce_phase.
<!--/answer-->

**Idempotence.** The workflow retries a task that failed. Why is that safe with the worker as
written, and what would go wrong if `run_map` *appended* its pairs to the shuffle file instead
of overwriting it? (~60 words)

<!--answer:idempotence-->
The worker is stateless and writes deterministic output paths (<job>/shuffle/split-<i>/part-<r>.json) via blob.upload_from_string, atomically overwriting any partial or prior attempt, making retries idempotent. If run_map appended instead of overwriting, a retry after a transient failure or timeout would duplicate that split's (word, 1) pairs in the shuffle file, inflating final word counts for every word in that split.
<!--/answer-->

**The chaos run.** What did you see in the execution log and in Logs Explorer when you ran
with `--chaos 0.3`? Did the job still succeed, and was the final answer still identical to the
local reference? (~50 words)

<!--answer:chaos_observations-->
With --chaos 0.3, Cloud Workflows logged 9 transient HTTP 503 failures across map and reduce branches and automatically retried each failed invocation with exponential backoff; Logs Explorer showed matching 503 responses on mr-worker. Despite the injected faults, the workflow succeeded in 35.8 s (matches_local: true), producing the exact same 2,221-word counts as the local reference.
<!--/answer-->
