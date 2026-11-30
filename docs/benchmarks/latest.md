# Latest performance reports

These reports use synthetic data and are intended to help application teams understand the measured costs and limits of the current implementation. The PostgreSQL results compare two revisions of the full search path; the multilingual results measure language transforms in isolation. See the [benchmark methodology](index.md) before drawing conclusions from the numbers.

<p id="report-status" role="status">Loading report metadata…</p>
<p id="report-provenance"></p>
<div id="postgres-report"></div>
<p id="language-metadata"></p>
<div id="language-report"></div>
<p id="report-downloads"></p>

<script>
(() => {
  const status = document.getElementById("report-status");
  const dataUrl = (name) => new URL(`../../data/${name}`, document.baseURI);
  const makeTable = (headings, rows) => {
    const table = document.createElement("table");
    const thead = table.createTHead().insertRow();
    for (const heading of headings) {
      const cell = document.createElement("th");
      cell.textContent = heading;
      thead.appendChild(cell);
    }
    const body = table.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      for (const value of row) {
        const cell = tr.insertCell();
        cell.textContent = String(value);
      }
    }
    return table;
  };
  const format = (value, digits = 2) => Number(value).toFixed(digits);
  Promise.all([
    fetch(dataUrl("comparison.json"), { cache: "no-store" }).then((response) => {
      if (!response.ok) throw new Error("The release benchmark comparison is not available");
      return response.json();
    }),
    fetch(dataUrl("language-jmh.json"), { cache: "no-store" }).then((response) => {
      if (!response.ok) throw new Error("The multilingual report is not available");
      return response.json();
    }),
    fetch(dataUrl("provenance.json"), { cache: "no-store" }).then((response) => {
      if (!response.ok) throw new Error("The report provenance is not available");
      return response.json();
    }),
  ]).then(([comparison, language, provenance]) => {
    if (comparison.schema !== "efs.benchmark-comparison.v1"
        || language.schema !== "efs.multilingual-component-report.v1"
        || provenance.schema !== "efs.published-benchmark.v1"
        || comparison.candidate_revision !== provenance.candidate_revision
        || language.source_revision !== provenance.candidate_revision) {
      throw new Error("Published report metadata does not match");
    }
    const provenanceNode = document.getElementById("report-provenance");
    provenanceNode.textContent = `Release ${provenance.release_tag} · candidate ${provenance.candidate_revision}`
      + ` · baseline ${provenance.baseline_revision}`;

    const metricLabels = [
      ["completed_throughput_qps", "Throughput (queries/s)", 2],
      ["warm_latency_ms_p50", "Warm p50 latency (ms)", 3],
      ["warm_latency_ms_p95", "Warm p95 latency (ms)", 3],
      ["warm_latency_ms_p99", "Warm p99 latency (ms)", 3],
      ["final_recall", "Final recall", 4],
      ["final_precision", "Final precision", 4],
      ["no_match_false_positive_rate", "No-match false-positive rate", 4],
      ["index_records_per_second", "Indexing (records/s)", 2],
    ];
    const postgresRows = comparison.results.flatMap((result) => metricLabels.map(([key, label, digits]) => {
      const values = result.metrics[key];
      const delta = values.delta_percent;
      return [result.mode, label, format(values.baseline, digits), format(values.candidate, digits),
        delta === null ? "n/a" : `${format(delta, 1)}%`];
    }));
    document.getElementById("postgres-report").replaceChildren(
      makeTable(["Mode", "Measure", "Baseline", "Candidate", "Change"], postgresRows),
    );
    document.getElementById("language-metadata").textContent =
      `Multilingual transforms · JMH ${language.environment.jmh_version} · Java ${language.environment.java_version} · `
      + `${language.environment.os_name} ${language.environment.architecture}`;
    const languageRows = language.results.map((result) => [
      result.language_tag,
      result.provider_id,
      format(result.throughput_ops_per_microsecond, 3),
      format(result.latency_p50_microseconds),
      format(result.latency_p95_microseconds),
      format(result.latency_p99_microseconds),
    ]);
    document.getElementById("language-report").replaceChildren(
      makeTable(["Language tag", "Provider", "Throughput (ops/µs)", "p50 (µs)", "p95 (µs)", "p99 (µs)"], languageRows),
    );
    const links = document.getElementById("report-downloads");
    for (const [name, label] of [["comparison.json", "PostgreSQL comparison JSON"],
      ["language-jmh.json", "Multilingual report JSON"], ["provenance.json", "Report provenance JSON"]]) {
      const link = document.createElement("a");
      link.href = dataUrl(name).toString();
      link.textContent = label;
      links.append(link, document.createTextNode(" · "));
    }
    status.textContent = "Reports loaded. Timing is informational and depends on the recorded runner and workload.";
  }).catch((error) => {
    status.textContent = `${error.message}. A report may not be available for this documentation release.`;
  });
})();
</script>
