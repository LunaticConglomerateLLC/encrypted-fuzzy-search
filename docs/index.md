---
hide:
  - navigation
  - toc
---

<div class="efs-hero" markdown>
<div class="efs-hero__content" markdown>

<span class="efs-hero__eyebrow">Encrypted fields · protected search index</span>

# Encrypted Fuzzy Search

EFS helps Java and Kotlin applications find exact or approximate matches for fields stored as ciphertext. It keeps search keys in the application and verifies retrieved candidates there.

[Check whether EFS fits](getting-started/index.md){ .md-button .md-button--primary }
[Read the security boundaries](security/index.md){ .md-button }

</div>
<div class="efs-hero__details">
  <p>What EFS provides</p>
  <ul>
    <li>Encrypted field values</li>
    <li>Keyed exact and n-gram tokens</li>
    <li>Bounded candidate retrieval</li>
    <li>Application-side matching</li>
  </ul>
  <p>Searchable tokens still reveal patterns about values and queries.</p>
</div>
</div>

## Choose a path

<div class="grid cards efs-path-grid" markdown>

-   **Assess the fit**

    Understand where encrypted fuzzy search helps and what information the index still reveals.

    [Read the fit guide →](getting-started/index.md)

-   **Explore the integration**

    Follow a Java example and see how PostgreSQL and Spring Boot fit into an application.

    [Start with a search →](getting-started/quickstart.md)

-   **Choose a search contract**

    Compare exact, bounded, and approximate candidate retrieval before setting accuracy expectations.

    [Review search modes →](guides/search-modes.md)

-   **Interpret the measurements**

    See what the synthetic benchmarks include, and where their results stop applying.

    [Read the benchmark guide →](benchmarks/index.md)

</div>

## What EFS does and does not do

EFS encrypts stored fields and creates keyed tokens that a PostgreSQL adapter can search. The application decrypts candidate records and checks them against the requested match rule. This reduces the plaintext stored in a database, but it does not make searchable data invisible.

An observer can learn patterns from token equality, frequency, overlap, posting-list sizes, and access behavior. Candidate limits can also cut off relevant records. EFS does not replace caller authorization, key management, database controls, or backup policy. Read the [security guide](security/index.md) before using real data.

## Current availability

EFS is not currently published as a Java package with supported Maven or Gradle coordinates. See [availability and installation](getting-started/installation.md) before planning an integration.

If you would like to improve EFS, see the [contribution guide](https://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search/blob/main/CONTRIBUTING.md).
