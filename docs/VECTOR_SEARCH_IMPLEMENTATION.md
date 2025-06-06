# Vector Search Implementation

This document describes the implementation of vector search capabilities for the AI Assistant's memory system using ChromaDB and sentence transformers.

## Overview

The vector search implementation enhances the memory system with semantic similarity search capabilities, allowing for more intelligent memory retrieval based on content meaning rather than just keyword matching.

## Architecture

### Components

1. **VectorSearchService** (`backend/memory/vector_service.py`)
   - Manages ChromaDB integration
   - Handles embedding generation using sentence transformers
   - Provides semantic search functionality

2. **Enhanced MemoryService** (`backend/memory/service.py`)
   - Integrates with VectorSearchService
   - Maintains vector embeddings alongside traditional memory storage
   - Provides fallback to keyword search when vector search is unavailable

3. **API Endpoints** (`backend/api/routes/memory.py`)
   - `/api/v1/memory/semantic-search` - Semantic search endpoint
   - `/api/v1/memory/similar` - Enhanced similarity search with filters
   - `/api/v1/memory/rebuild-index` - Vector index rebuilding

4. **CLI Commands** (`cli/commands/memory.py`)
   - `semantic-search` - Perform semantic search from CLI
   - `similar` - Enhanced similarity search with additional filters
   - `rebuild-index` - Rebuild vector index

## Features

### Semantic Search
- Uses sentence transformers (all-MiniLM-L6-v2) for embedding generation
- ChromaDB for efficient vector storage and similarity search
- Configurable similarity thresholds
- Support for metadata filtering

### Automatic Embedding Management
- Embeddings are automatically created when memories are added
- Embeddings are updated when memory content changes
- Embeddings are removed when memories are deleted
- Batch processing for efficient index rebuilding

### Fallback Mechanism
- Falls back to keyword-based search if vector search is unavailable
- Graceful degradation ensures system continues to function

### Performance Optimizations
- Async/await pattern for non-blocking operations
- Batch embedding generation for bulk operations
- Configurable connection settings for ChromaDB

## Configuration

### Environment Variables

```bash
# ChromaDB Configuration
CHROMADB_HOST=localhost
CHROMADB_PORT=8000

# Optional: Authentication (if using ChromaDB with auth)
CHROMADB_AUTH_PROVIDER=chromadb.auth.basic.BasicAuthClientProvider
CHROMADB_AUTH_CREDENTIALS=admin:admin
```

### Dependencies

```toml
# Vector Database and Embeddings
chromadb = "0.4.18"
sentence-transformers = "2.2.2"
numpy = "<2.0"  # Compatibility requirement
```

## Usage Examples

### API Usage

#### Semantic Search
```bash
curl -X POST "http://localhost:8080/api/v1/memory/semantic-search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "machine learning algorithms",
    "limit": 10,
    "threshold": 0.7,
    "memory_type": "research"
  }'
```

#### Enhanced Similarity Search
```bash
curl "http://localhost:8080/api/v1/memory/similar?content=neural networks&limit=5&threshold=0.8&agent_id=123"
```

#### Rebuild Vector Index
```bash
curl -X POST "http://localhost:8080/api/v1/memory/rebuild-index"
```

### CLI Usage

#### Semantic Search
```bash
pa memory semantic-search "machine learning concepts" --limit 10 --threshold 0.8 --type research
```

#### Enhanced Similarity Search
```bash
pa memory similar "neural networks" --threshold 0.7 --agent-id 123 --type conversation
```

#### Rebuild Index
```bash
pa memory rebuild-index --yes
```

### Python API Usage

```python
from backend.memory.service import memory_service

# Semantic search
results = await memory_service.semantic_search(
    query="machine learning algorithms",
    limit=10,
    threshold=0.7,
    memory_type="research"
)

# Similarity search with filters
similar_memories = await memory_service.get_memories_by_similarity(
    content="neural networks",
    limit=5,
    threshold=0.8,
    agent_id=agent_uuid,
    memory_type="conversation"
)

# Rebuild vector index
result = await memory_service.rebuild_vector_index()
```

## Technical Details

### Embedding Model
- **Model**: all-MiniLM-L6-v2
- **Dimensions**: 384
- **Language**: English (optimized)
- **Performance**: Fast inference, good quality for general text

### Vector Database
- **Database**: ChromaDB
- **Collection**: memory_embeddings
- **Distance Metric**: Cosine similarity (default)
- **Storage**: Persistent storage with metadata

### Similarity Scoring
- Similarity scores range from 0.0 to 1.0
- Higher scores indicate greater similarity
- Configurable threshold for filtering results
- Distance is converted to similarity: `similarity = 1 - distance`

## Performance Considerations

### Embedding Generation
- Embeddings are generated asynchronously to avoid blocking
- Batch processing for multiple memories
- Model loaded once and reused for efficiency

### Vector Search
- ChromaDB provides efficient similarity search
- Metadata filtering reduces search space
- Configurable result limits prevent excessive memory usage

### Caching
- Embedding model is cached after first load
- ChromaDB handles internal caching of vectors
- Memory service maintains traditional caching for full objects

## Error Handling

### Graceful Degradation
- Vector search failures fall back to keyword search
- Service continues to function if ChromaDB is unavailable
- Clear error messages for debugging

### Initialization
- Service initializes ChromaDB connection on first use
- Handles connection failures gracefully
- Provides status information via stats endpoint

## Monitoring and Statistics

### Vector Search Statistics
```python
stats = await memory_service.get_memory_stats()
print(stats['vector_search'])
# Output:
# {
#   "status": "available",
#   "total_embeddings": 1500,
#   "collection_name": "memory_embeddings",
#   "embedding_model": "all-MiniLM-L6-v2",
#   "embedding_dimension": 384
# }
```

### Health Checks
- Vector search availability status
- Embedding count vs memory count
- Model initialization status

## Testing

### Unit Tests
- `tests/test_vector_search.py` - Core vector search functionality
- `tests/test_memory_api_vector.py` - API endpoint testing
- `tests/test_cli_vector_search.py` - CLI command testing

### Integration Tests
- Memory service integration with vector search
- API endpoint integration
- CLI command integration

### Running Tests
```bash
# Run vector search tests
PYTHONPATH=. python -m pytest tests/test_vector_search.py -v

# Run API tests
PYTHONPATH=. python -m pytest tests/test_memory_api_vector.py -v

# Run CLI tests
PYTHONPATH=. python -m pytest tests/test_cli_vector_search.py -v
```

## Troubleshooting

### Common Issues

1. **ChromaDB Connection Failed**
   - Check if ChromaDB server is running
   - Verify host and port configuration
   - Check authentication credentials

2. **Embedding Model Download**
   - First run downloads the model (may take time)
   - Ensure internet connection for model download
   - Check disk space for model storage

3. **NumPy Compatibility**
   - Use NumPy < 2.0 for ChromaDB compatibility
   - Update dependencies if compatibility issues arise

4. **Memory Usage**
   - Monitor memory usage with large embedding sets
   - Consider batch size limits for bulk operations
   - Use appropriate similarity thresholds

### Debug Mode
Enable debug logging to troubleshoot issues:
```python
import logging
logging.getLogger('backend.memory.vector_service').setLevel(logging.DEBUG)
```

## Future Enhancements

### Planned Features
1. **Multiple Embedding Models**
   - Support for different embedding models
   - Model selection based on content type
   - Multilingual embedding support

2. **Advanced Filtering**
   - Date range filtering
   - Complex metadata queries
   - Hierarchical filtering

3. **Performance Optimizations**
   - Embedding caching strategies
   - Incremental index updates
   - Distributed vector storage

4. **Analytics**
   - Search quality metrics
   - Usage analytics
   - Performance monitoring

### Configuration Enhancements
- Dynamic model switching
- Advanced ChromaDB configuration
- Custom similarity functions

## Security Considerations

### Data Privacy
- Embeddings are derived from content but don't contain raw text
- ChromaDB access should be secured in production
- Consider encryption for sensitive embeddings

### Access Control
- Implement proper authentication for ChromaDB
- Filter search results based on user permissions
- Audit vector search operations

## Deployment

### Production Setup
1. Deploy ChromaDB server with persistent storage
2. Configure authentication and access control
3. Set up monitoring and alerting
4. Plan for backup and recovery

### Scaling Considerations
- ChromaDB can be scaled horizontally
- Consider embedding generation load
- Monitor vector storage growth
- Plan for index maintenance

## Conclusion

The vector search implementation significantly enhances the memory system's capabilities by providing semantic similarity search. The implementation is designed to be robust, performant, and maintainable while providing a smooth upgrade path from the existing keyword-based search system.