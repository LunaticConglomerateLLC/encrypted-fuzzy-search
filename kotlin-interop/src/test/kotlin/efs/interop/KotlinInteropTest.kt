package efs.interop

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.AuthenticatedFieldCipher
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.ExactBlindIndexer
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.MasterKeyProvider
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.NgramBlindIndexer
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.ScopedKeyDeriver
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.language.CanonicalTextNormalizer
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.EncryptedFuzzySearchService
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.IndexLeakage
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedDeletionStrategy
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedExactStrategy
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedNgramStrategy
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.SearchOutcome
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.SearchPolicy
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.SearchRequest
import javax.crypto.spec.SecretKeySpec
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class KotlinInteropTest {
    private val rootKey = SecretKeySpec(ByteArray(32) { (it + 1).toByte() }, "HmacSHA256")

    /** SAM conversion of the Java functional interface. */
    private val keys = ScopedKeyDeriver(MasterKeyProvider { rootKey })

    private fun approximateService(repository: InMemoryRepository) =
        EncryptedFuzzySearchService(
            keys,
            AuthenticatedFieldCipher(),
            CanonicalTextNormalizer(),
            listOf(
                ProtectedExactStrategy(ExactBlindIndexer()),
                ProtectedNgramStrategy(2, NgramBlindIndexer()),
                ProtectedNgramStrategy(3, NgramBlindIndexer()),
            ),
            repository,
        )

    private fun boundedService(repository: InMemoryRepository) =
        EncryptedFuzzySearchService(
            keys,
            AuthenticatedFieldCipher(),
            CanonicalTextNormalizer(),
            listOf(
                ProtectedExactStrategy(ExactBlindIndexer()),
                ProtectedDeletionStrategy(
                    ExactBlindIndexer(),
                    1,
                    ProtectedDeletionStrategy.DEFAULT_MAX_INPUT_CODE_POINTS,
                    ProtectedDeletionStrategy.DEFAULT_MAX_TOKEN_COUNT,
                ),
            ),
            repository,
            SearchPolicy(
                setOf("efs-exact", "efs-delete-r1"),
                setOf(IndexLeakage.EQUALITY, IndexLeakage.FREQUENCY, IndexLeakage.TOKEN_OVERLAP),
            ),
        )

    @Test
    fun approximateSearchFromKotlin() {
        val service = approximateService(InMemoryRepository())
        listOf("smith", "smyth", "jones").forEachIndexed { index, name ->
            service.indexValue("tenant", "surname", "r$index", "k1", name)
        }
        val outcome: SearchOutcome =
            service.search(SearchRequest.approximate("tenant", "surname", "k1", "smth", 50, 0.5))
        // Java record components are reachable as Kotlin properties.
        val values = outcome.matches.map { it.value }
        assertTrue("smith" in values, "matches: $values")
        assertFalse("jones" in values)
        assertFalse(outcome.candidateRetrievalComplete(), "n-gram retrieval must not claim completeness")
        assertEquals(listOf("efs-exact", "efs-ngram-2", "efs-ngram-3").toSet(), outcome.strategyIds.toSet())
    }

    @Test
    fun boundedSearchAndDeleteFromKotlin() {
        val repository = InMemoryRepository()
        val service = boundedService(repository)
        service.indexValue("tenant", "surname", "r1", "k1", "smith")
        val outcome =
            service.search(SearchRequest.boundedFuzzy("tenant", "surname", "k1", "smyth", 1, 50, 0.0))
        assertEquals(listOf("smith"), outcome.matches.map { it.value })
        assertTrue(outcome.candidateRetrievalComplete())
        service.delete("tenant", "surname", "r1")
        val after =
            service.search(SearchRequest.boundedFuzzy("tenant", "surname", "k1", "smyth", 1, 50, 0.0))
        assertTrue(after.matches.isEmpty())
    }

    @Test
    fun javaNullabilityIsNotEnforcedAtCompileTime() {
        val service = approximateService(InMemoryRepository())
        // No nullability annotations: the Kotlin compiler accepts a null here, so the failure is a
        // runtime exception rather than a compile-time error.
        val nullValue: String? = null
        val failure =
            assertFailsWith<RuntimeException> {
                service.indexValue("tenant", "surname", "r1", "k1", nullValue)
            }
        println("null value rejected at runtime with ${failure::class.qualifiedName}: ${failure.message}")
    }

    @Test
    fun byteArrayComponentsAreCopiedDefensively() {
        val repository = InMemoryRepository()
        val service = approximateService(repository)
        service.indexValue("tenant", "surname", "r1", "k1", "smith")
        val candidate = repository.all().single()
        val first = candidate.ciphertext
        first[0] = (first[0] + 1).toByte()
        assertTrue(!first.contentEquals(candidate.ciphertext), "accessor must return a copy")
    }
}
