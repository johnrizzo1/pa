# Advanced Search Capabilities

This document describes the advanced search capabilities implemented for the memory system as part of Week 13-14's Advanced Features phase.

## Overview

The memory system now supports sophisticated search capabilities beyond basic keyword matching, including:

- Filtering by metadata/tags
- Date/time range filtering
- Relevance scoring improvements
- Pagination and sorting options

## API Endpoint

The enhanced search capabilities are available through the existing `/api/v1/memory/search` endpoint:

```
POST /api/v1/memory/search
```

## Request Parameters

The search endpoint accepts the following parameters:

| Parameter | Type | Description |
|-----------|------|-------------|
| `query` | string | Optional text to search for in content |
| `memory_type` | string | Optional memory type filter |
| `agent_id` | UUID | Optional agent ID filter |
| `session_id` | string | Optional session ID filter |
| `collection_id` | UUID | Optional collection ID filter |
| `tags` | string[] | Optional list of tags to filter by |
| `limit` | integer | Maximum number of results to return (default: 50, max: 100) |
| `offset` | integer | Number of results to skip for pagination (default: 0) |
| `min_importance` | float | Optional minimum importance score (0.0-1.0) |
| `created_after` | datetime | Optional filter for entries created after this datetime |
| `created_before` | datetime | Optional filter for entries created before this datetime |
| `updated_after` | datetime | Optional filter for entries updated after this datetime |
| `updated_before` | datetime | Optional filter for entries updated before this datetime |
| `accessed_after` | datetime | Optional filter for entries accessed after this datetime |
| `accessed_before` | datetime | Optional filter for entries accessed before this datetime |
| `metadata_filters` | object | Optional metadata key-value pairs to filter by |
| `sort_by` | string | Optional field to sort by (created_at, updated_at, accessed_at, importance_score) |
| `sort_order` | string | Sort direction, either "asc" or "desc" (default: "desc") |
| `include_total` | boolean | Whether to include total count in response (default: false) |

## Example Requests

### Basic Text Search

```json
{
  "query": "project architecture",
  "limit": 10
}
```

### Metadata Filtering

```json
{
  "metadata_filters": {
    "project": "AI Assistant",
    "priority": "high",
    "details.component": "memory"
  },
  "limit": 20
}
```

The `metadata_filters` parameter supports nested fields using dot notation.

### Date Range Filtering

```json
{
  "created_after": "2025-05-01T00:00:00Z",
  "created_before": "2025-06-01T00:00:00Z",
  "sort_by": "created_at",
  "sort_order": "desc"
}
```

### Tag Filtering

```json
{
  "tags": ["important", "technical"],
  "limit": 50
}
```

### Combined Search with Sorting and Pagination

```json
{
  "query": "memory system",
  "memory_type": "technical",
  "tags": ["architecture"],
  "min_importance": 0.7,
  "metadata_filters": {
    "project": "AI Assistant"
  },
  "sort_by": "importance_score",
  "sort_order": "desc",
  "limit": 10,
  "offset": 0,
  "include_total": true
}
```

## Response Format

The search endpoint returns a JSON object with the following structure:

```json
{
  "query": "memory system",
  "results": [
    {
      "id": "123e4567-e89b-12d3-a456-426614174000",
      "content": "Memory system architecture document",
      "memory_type": "technical",
      "metadata": {
        "project": "AI Assistant",
        "priority": "high",
        "details": {
          "component": "memory",
          "version": "1.0"
        }
      },
      "collection_id": "123e4567-e89b-12d3-a456-426614174001",
      "agent_id": "123e4567-e89b-12d3-a456-426614174002",
      "session_id": "session-123",
      "importance_score": 0.9,
      "tags": ["architecture", "important", "technical"],
      "created_at": "2025-05-15T10:30:00Z",
      "updated_at": "2025-05-15T10:30:00Z"
    },
    // Additional results...
  ],
  "total": 42,
  "limit": 10,
  "offset": 0,
  "sort": {
    "field": "importance_score",
    "order": "desc"
  },
  "date_filters": {
    "created": {
      "after": "2025-05-01T00:00:00Z",
      "before": "2025-06-01T00:00:00Z"
    }
  },
  "metadata_filters": {
    "project": "AI Assistant"
  }
}
```

When `include_total` is set to `true`, the response includes the total number of matching results, which is useful for pagination.

## Implementation Details

### Metadata Filtering

The system supports filtering by metadata fields, including nested fields using dot notation. For example, `metadata_filters.details.component` will filter based on the `component` field within the `details` object in the metadata.

### Relevance Scoring

For text searches, the system uses a combination of:

1. Keyword matching with word-level analysis
2. Importance score weighting
3. Recency factor

For multi-word queries, the system attempts to match all words, giving higher scores to entries that contain more of the query words.

### Pagination

The system supports standard offset-based pagination with `limit` and `offset` parameters. When `include_total` is set to `true`, the response includes the total count of matching entries, which is useful for implementing pagination controls.

### Sorting Options

Results can be sorted by:

- `created_at`: When the memory was created
- `updated_at`: When the memory was last updated
- `accessed_at`: When the memory was last accessed
- `importance_score`: The importance score of the memory

The sort direction can be specified as `asc` (ascending) or `desc` (descending).

## CLI Usage

The CLI has been updated to support the advanced search capabilities:

```bash
# Search with metadata filters
python cli_main.py memory search --metadata-filters '{"project": "AI Assistant", "priority": "high"}'

# Search with date range
python cli_main.py memory search --created-after "2025-05-01" --created-before "2025-06-01"

# Search with sorting
python cli_main.py memory search --sort-by importance_score --sort-order desc

# Combined search with pagination
python cli_main.py memory search --query "memory" --tags technical --min-importance 0.7 --limit 10 --offset 0 --include-total
```

## Future Enhancements

Future enhancements to the search capabilities may include:

1. Full-text search with PostgreSQL's full-text search capabilities
2. More sophisticated relevance scoring algorithms
3. Faceted search for better filtering
4. Search result highlighting
5. Search suggestions and autocomplete