package efs.interop

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.EncryptedSearchDocument
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedToken
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.SearchCandidate
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.TokenIndexRepository

/** A Kotlin implementation of the Java repository interface, used to check source-level interop. */
class InMemoryRepository : TokenIndexRepository {
    private val documents = LinkedHashMap<Triple<String, String, String>, EncryptedSearchDocument>()

    override fun initializeSchema() = Unit

    fun all(): List<EncryptedSearchDocument> = documents.values.toList()

    override fun upsert(document: EncryptedSearchDocument) {
        documents[Triple(document.tenantId, document.fieldId, document.recordId)] = document
    }

    override fun findCandidates(
        tenantId: String,
        fieldId: String,
        keyId: String,
        queryTokens: List<ProtectedToken>,
        limit: Int,
    ): List<SearchCandidate> {
        val wanted = queryTokens.toSet()
        return documents.values
            .filter { it.tenantId == tenantId && it.fieldId == fieldId && it.keyId == keyId }
            .map { document -> document to document.protectedTokens.toSet().count { it in wanted } }
            .filter { (_, overlap) -> overlap > 0 }
            .sortedWith(compareByDescending<Pair<EncryptedSearchDocument, Int>> { it.second }.thenBy { it.first.recordId })
            .take(limit)
            .map { (document, overlap) ->
                SearchCandidate(document.recordId, document.keyId, document.transformVersion, document.ciphertext, overlap)
            }
    }

    override fun delete(tenantId: String, fieldId: String, recordId: String) {
        documents.remove(Triple(tenantId, fieldId, recordId))
    }
}
