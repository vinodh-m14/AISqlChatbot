"""
Practical Examples - AI SQL Chatbot
Real-world usage scenarios and examples
"""

# ============================================================
# EXAMPLE 1: Basic Usage
# ============================================================

from chatbot import SQLChatbot

# Setup database connection
db_config = {
    "type": "postgres",
    "host": "localhost",
    "port": 5432,
    "user": "postgres",
    "password": "password",
    "database": "company_db"
}

# Initialize chatbot
chatbot = SQLChatbot(db_config, ai_provider="openai")

# Query 1: Sales Analysis
result = chatbot.process_query(
    "What are the top 5 products by revenue this month?",
    date_context="2026-05-12"
)

print("Query:", result['original_query'])
print("SQL:", result['sql_query'])
print("Results:", result['results'])
print("Summary:", result['summary'])

# ============================================================
# EXAMPLE 2: Customer Analysis
# ============================================================

result = chatbot.process_query(
    "Show me customers from California who spent more than $5000 in the last quarter"
)

# Results might be:
# SQL: SELECT c.id, c.name, c.state, SUM(o.total) as total_spent
#      FROM customers c JOIN orders o ON c.id = o.customer_id
#      WHERE c.state = 'CA' AND o.date >= CURRENT_DATE - INTERVAL '3 months'
#      GROUP BY c.id, c.name, c.state
#      HAVING SUM(o.total) > 5000

# ============================================================
# EXAMPLE 3: Time-based Analysis
# ============================================================

result = chatbot.process_query(
    "Compare sales performance between May and June",
    date_context="2026-05-12"
)

# The chatbot automatically handles date logic with context

# ============================================================
# EXAMPLE 4: Complex Multi-table Query
# ============================================================

result = chatbot.process_query(
    "Which employees in the sales department have closed deals worth over $100,000 this year?",
    date_context="2026-05-12"
)

# Handles complex joins:
# employees → sales_department → deals → sales

# ============================================================
# EXAMPLE 5: Aggregation Queries
# ============================================================

result = chatbot.process_query(
    "What's the average order value by product category?"
)

# SQL: SELECT pc.name, AVG(oi.quantity * oi.price) as avg_value
#      FROM orders o
#      JOIN order_items oi ON o.id = oi.order_id
#      JOIN products p ON oi.product_id = p.id
#      JOIN product_categories pc ON p.category_id = pc.id
#      GROUP BY pc.name
#      ORDER BY avg_value DESC

# ============================================================
# EXAMPLE 6: Using with Django REST API
# ============================================================

"""
# In your Django app, make HTTP requests:

import requests
import json

BASE_URL = "http://localhost:8000/api"
HEADERS = {"Authorization": "Token YOUR_API_TOKEN"}

# Execute a query
query_data = {
    "query": "Show me top 10 customers by lifetime value",
    "data_source_id": 1,
    "date_context": "2026-05-12"
}

response = requests.post(
    f"{BASE_URL}/query-logs/execute_query/",
    json=query_data,
    headers=HEADERS
)

result = response.json()
print(result['summary'])
print(f"Found {result['row_count']} rows")
"""

# ============================================================
# EXAMPLE 7: Error Handling
# ============================================================

def process_query_with_error_handling(query_text):
    try:
        result = chatbot.process_query(query_text)
        
        if result['status'] == 'success':
            print(f"✓ Success: {result['row_count']} rows returned")
            print(f"Summary: {result['summary']}")
        else:
            print(f"✗ Error: {result['error']}")
            return None
            
        return result['results']
        
    except Exception as e:
        print(f"Exception occurred: {str(e)}")
        return None

# Usage
data = process_query_with_error_handling("Show recent orders")

# ============================================================
# EXAMPLE 8: Batch Processing Multiple Queries
# ============================================================

queries = [
    "What's our total revenue this month?",
    "How many new customers did we acquire?",
    "What's the average customer satisfaction score?",
    "Which products are out of stock?"
]

results_summary = {}

for query in queries:
    result = chatbot.process_query(query, date_context="2026-05-12")
    results_summary[query] = {
        "status": result['status'],
        "row_count": result.get('row_count', 0),
        "summary": result.get('summary', result.get('error', 'Unknown error'))
    }

for query, summary in results_summary.items():
    print(f"\n{query}")
    print(f"  Status: {summary['status']}")
    print(f"  Rows: {summary['row_count']}")
    print(f"  Summary: {summary['summary']}")

# ============================================================
# EXAMPLE 9: Real-time Dashboard Data
# ============================================================

def get_dashboard_metrics():
    """Fetch key metrics for a dashboard"""
    metrics = {}
    
    # Total Sales
    result = chatbot.process_query("What is the total sales amount this month?")
    metrics['total_sales'] = result['results'][0] if result['results'] else {}
    
    # Active Customers
    result = chatbot.process_query("How many active customers do we have?")
    metrics['active_customers'] = result['results'][0] if result['results'] else {}
    
    # Orders This Month
    result = chatbot.process_query("How many orders were placed this month?")
    metrics['orders_this_month'] = result['results'][0] if result['results'] else {}
    
    # Average Order Value
    result = chatbot.process_query("What's the average order value?")
    metrics['avg_order_value'] = result['results'][0] if result['results'] else {}
    
    return metrics

dashboard = get_dashboard_metrics()
print(json.dumps(dashboard, indent=2))

# ============================================================
# EXAMPLE 10: Export Results to Different Formats
# ============================================================

import csv
import json
from datetime import datetime

def export_results(result, format='csv', filename=None):
    """Export query results to various formats"""
    
    if not filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"query_results_{timestamp}"
    
    if format == 'csv':
        filename = f"{filename}.csv"
        with open(filename, 'w', newline='') as f:
            if result['results']:
                writer = csv.DictWriter(f, fieldnames=result['results'][0].keys())
                writer.writeheader()
                writer.writerows(result['results'])
        print(f"✓ Exported to {filename}")
    
    elif format == 'json':
        filename = f"{filename}.json"
        with open(filename, 'w') as f:
            json.dump({
                'query': result['original_query'],
                'sql': result['sql_query'],
                'results': result['results'],
                'summary': result['summary'],
                'row_count': result['row_count']
            }, f, indent=2)
        print(f"✓ Exported to {filename}")
    
    elif format == 'html':
        filename = f"{filename}.html"
        html = f"""
        <html>
        <head><title>Query Results</title></head>
        <body>
            <h1>Query Results</h1>
            <p><strong>Query:</strong> {result['original_query']}</p>
            <p><strong>Summary:</strong> {result['summary']}</p>
            <p><strong>Rows:</strong> {result['row_count']}</p>
            <table border="1">
                <tr>
                    {"".join(f"<th>{key}</th>" for key in result['results'][0].keys())}
                </tr>
                {"".join(f"<tr>{''.join(f'<td>{row[key]}</td>' for key in row.keys())}</tr>" for row in result['results'])}
            </table>
        </body>
        </html>
        """
        with open(filename, 'w') as f:
            f.write(html)
        print(f"✓ Exported to {filename}")

# Usage
result = chatbot.process_query("Show top 100 customers")
export_results(result, format='csv')
export_results(result, format='json')
export_results(result, format='html')

# ============================================================
# EXAMPLE 11: Scheduled Queries with APScheduler
# ============================================================

"""
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime

scheduler = BackgroundScheduler()

def daily_report():
    '''Generate daily summary report'''
    queries = [
        "Total orders today",
        "Total revenue today",
        "New customers today",
        "Average satisfaction score today"
    ]
    
    print(f"\\n=== Daily Report - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===")
    
    for query in queries:
        result = chatbot.process_query(query)
        print(f"{query}: {result['summary']}")

# Schedule daily at 9 AM
scheduler.add_job(daily_report, 'cron', hour=9, minute=0)
scheduler.start()
"""

# ============================================================
# EXAMPLE 12: Streaming Large Result Sets
# ============================================================

def process_large_query(query, batch_size=1000):
    """Process queries with large result sets in batches"""
    
    # Add LIMIT to first query to get count
    count_result = chatbot.process_query(query + " LIMIT 1")
    
    # Process in batches
    offset = 0
    while True:
        # Modify query with OFFSET/LIMIT
        batch_query = f"{query} LIMIT {batch_size} OFFSET {offset}"
        result = chatbot.process_query(batch_query)
        
        if not result['results']:
            break
        
        # Process batch
        yield result['results']
        
        offset += batch_size

# Usage
for batch in process_large_query("SELECT * FROM orders"):
    print(f"Processing batch of {len(batch)} orders...")
    # Process each batch

# ============================================================
# EXAMPLE 13: Caching Frequent Queries
# ============================================================

from functools import lru_cache
from datetime import datetime, timedelta

class CachedChatbot:
    def __init__(self, chatbot, cache_ttl=3600):  # 1 hour cache
        self.chatbot = chatbot
        self.cache = {}
        self.cache_ttl = cache_ttl
    
    def process_query(self, query, date_context=None):
        cache_key = f"{query}:{date_context}"
        
        # Check cache
        if cache_key in self.cache:
            cached_result, timestamp = self.cache[cache_key]
            if datetime.now() - timestamp < timedelta(seconds=self.cache_ttl):
                print(f"[CACHE HIT] {query}")
                return cached_result
        
        # Execute and cache
        result = self.chatbot.process_query(query, date_context)
        self.cache[cache_key] = (result, datetime.now())
        print(f"[CACHE MISS] {query}")
        return result

# Usage
cached_chatbot = CachedChatbot(chatbot, cache_ttl=3600)
result = cached_chatbot.process_query("Show top products")  # Hits AI
result = cached_chatbot.process_query("Show top products")  # Cache hit

print("\\n=== AI SQL Chatbot Examples Complete ===")
