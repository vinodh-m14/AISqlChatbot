# AI SQL Chatbot - Setup & Usage Guide

## 🚀 Quick Start

### 1. Installation

```bash
# Clone/navigate to project directory
cd "c:\Users\acer\OneDrive\Desktop\AI SQL"

# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

Create a `.env` file in the project root:

```env
# Database Configuration
DB_TYPE=postgres              # postgres, mysql, or sqlite
DB_HOST=localhost
DB_PORT=5432
DB_NAME=your_database
DB_USER=your_user
DB_PASSWORD=your_password

# AI Provider
AI_PROVIDER=openai            # openai or claude
OPENAI_API_KEY=your-openai-api-key
ANTHROPIC_API_KEY=your-anthropic-api-key

# Django
SECRET_KEY=your-django-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
```

### 3. Database Setup (Django)

```bash
# Create migrations
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser
```

### 4. Run the Application

**Standalone Python Script:**
```bash
python chatbot.py
```

**Django Development Server:**
```bash
python manage.py runserver
```

**Production (Gunicorn):**
```bash
gunicorn config.wsgi:application --bind 0.0.0.0:8000
```

---

## 📋 Usage Examples

### Using Standalone Python Script

```python
from chatbot import SQLChatbot

# Configure database
db_config = {
    "type": "postgres",
    "host": "localhost",
    "user": "postgres",
    "password": "password",
    "database": "sales_db",
    "port": 5432
}

# Initialize chatbot
chatbot = SQLChatbot(db_config, ai_provider="openai")

# Process natural language query
result = chatbot.process_query(
    "Show me total sales by region for May 2026",
    date_context="2026-05-12"
)

# Results
print(f"SQL: {result['sql_query']}")
print(f"Rows: {result['row_count']}")
print(f"Summary: {result['summary']}")
```

### Using Django REST API

**1. Create Data Source:**
```bash
curl -X POST http://localhost:8000/api/data-sources/ \
  -H "Authorization: Token YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Production DB",
    "db_type": "postgres",
    "host": "prod-db.example.com",
    "port": 5432,
    "database": "sales",
    "username": "db_user",
    "password": "db_password"
  }'
```

**2. Test Connection:**
```bash
curl -X POST http://localhost:8000/api/data-sources/1/test_connection/ \
  -H "Authorization: Token YOUR_TOKEN"
```

**3. Refresh Schema:**
```bash
curl -X POST http://localhost:8000/api/data-sources/1/refresh_schema/ \
  -H "Authorization: Token YOUR_TOKEN"
```

**4. Execute Query:**
```bash
curl -X POST http://localhost:8000/api/query-logs/execute_query/ \
  -H "Authorization: Token YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Show me top 10 customers by purchase amount",
    "data_source_id": 1,
    "date_context": "2026-05-12"
  }'
```

**5. Get Query History:**
```bash
curl http://localhost:8000/api/query-logs/history/ \
  -H "Authorization: Token YOUR_TOKEN"
```

---

## 🏗️ Architecture

### Pipeline Flow:
```
User Query
    ↓
[SQL Generator] - Converts NL to SQL using AI
    ↓
[Database Executor] - Executes SQL and retrieves results
    ↓
[Result Summarizer] - Generates AI summary of results
    ↓
Result with Summary
```

### Component Architecture:

```
SQLChatbot (Main Orchestrator)
├── SQLGenerator (AI NL→SQL conversion)
├── DatabaseExecutor (Query execution & schema management)
└── ResultSummarizer (AI result analysis)
```

---

## 🗄️ Supported Databases

| Database | Status | Driver |
|----------|--------|--------|
| PostgreSQL | ✅ Full | psycopg2 |
| MySQL | ✅ Full | mysql-connector |
| SQLite | ✅ Full | sqlite3 |
| SQL Server | ⚠️ Partial | pyodbc (install separately) |

---

## 🤖 Supported AI Providers

| Provider | Model | Status |
|----------|-------|--------|
| OpenAI | GPT-4 | ✅ Active |
| Anthropic | Claude 3 Opus | ✅ Active |

---

## 📊 Database Schema Handling

The chatbot automatically:
- Introspects database schema (up to 500 tables initially)
- Caches schema for performance
- Supports tables with 120+ columns
- Handles complex relationships and JOINs

**Schema Information Provided to AI:**
- Table names and columns
- Column data types
- Primary/Foreign key relationships
- Table row counts

---

## ⚙️ Configuration Options

### chatbot.py
- `SQL_QUERY_LIMIT`: Max rows returned (default: 1000)
- `SQL_QUERY_TIMEOUT`: Query timeout in seconds (default: 30)

### Django Settings
- `AI_PROVIDER`: Default AI model to use
- `LOG_QUERIES`: Enable query logging
- `CACHE_SCHEMA`: Enable schema caching

---

## 🔒 Security Considerations

1. **API Authentication**: Use Django Token Authentication or OAuth2
2. **Database Credentials**: Store in environment variables, use encryption
3. **SQL Injection**: Parameterized queries used by default
4. **Rate Limiting**: Implement for API endpoints
5. **Query Logging**: All queries logged for audit trail

---

## 🐛 Troubleshooting

### "Connection refused" error
- Verify database is running
- Check host, port, credentials in config
- Use `test_connection()` endpoint

### "API key invalid"
- Verify OPENAI_API_KEY or ANTHROPIC_API_KEY in .env
- Check API key permissions
- Ensure sufficient API quota

### "Schema too large"
- Only first 50 tables sent to AI for SQL generation
- Use schema focusing for specific tables
- Create views for complex schemas

### Slow queries
- Check SQL_QUERY_TIMEOUT setting
- Use LIMIT clause for large result sets
- Index frequently queried columns

---

## 📈 Performance Tips

1. **Cache Schema**: Reduces LLM prompt size
2. **Result Pagination**: Limit returned rows
3. **Query Templates**: Pre-define common queries
4. **Database Indexing**: Index columns used in WHERE clauses
5. **Connection Pooling**: Use for production deployments

---

## 🧪 Testing

```bash
# Run tests
pytest tests/

# Test with coverage
pytest --cov=. tests/

# Type checking
mypy .
```

---

## 📝 API Response Format

```json
{
  "status": "success",
  "original_query": "Show me sales by region",
  "sql_query": "SELECT region, SUM(amount) FROM sales WHERE date >= '2026-05-01' GROUP BY region",
  "results": [
    {"region": "North", "SUM": 50000},
    {"region": "South", "SUM": 45000}
  ],
  "summary": "The analysis shows North region with $50,000 and South region with $45,000 in total sales for May 2026.",
  "row_count": 2,
  "execution_time_ms": 245,
  "timestamp": "2026-05-12T10:30:00Z"
}
```

---

## 🚀 Next Steps

1. Configure your database connection
2. Set up AI provider credentials
3. Run Django migrations
4. Execute test queries
5. Create custom query templates for your use cases
6. Deploy to production

---

## 📞 Support

For issues or questions:
1. Check troubleshooting section
2. Review API documentation in urls.py
3. Check application logs
4. Verify database connectivity

---

## 📄 License

This project is provided as-is for your use.

**Last Updated**: May 12, 2026
