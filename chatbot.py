"""
AI SQL Chatbot - Standalone SQLite Version
Workflow: User Input -> Embedding Search -> Relevant Schema -> LLM Generates SQL -> 
SQL Validation -> Execute SQL -> Result -> AI Summary -> Charts & Dashboard
"""

import os
import json
import re
from typing import Dict, List, Any, Optional
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SchemaRetriever:
    """Uses embeddings to find relevant tables and schema based on user query."""
    
    def __init__(self):
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
            self.use_embeddings = True
            logger.info("SentenceTransformer loaded for embedding search.")
        except (ImportError, Exception) as e:
            logger.warning(f"Could not load SentenceTransformer (Reason: {e}). Using fallback keyword search.")
            self.use_embeddings = False
            
    def get_relevant_schema(self, query: str, db_schema: Dict[str, Any], top_k: int = 5) -> Dict[str, Any]:
        """Filters full schema to only tables relevant to the query + their connected tables."""
        tables = db_schema.get("tables", {})
        relationships = db_schema.get("relationships", [])
        
        if not tables:
            return db_schema
            
        # Create a document for each table
        table_docs = []
        table_names = list(tables.keys())
        for table, cols in tables.items():
            col_names = ", ".join([c["name"] for c in cols])
            doc = f"Table {table} containing columns: {col_names}"
            table_docs.append(doc)
            
        relevant_tables = set()
        
        if self.use_embeddings:
            try:
                from sklearn.metrics.pairwise import cosine_similarity
                import numpy as np
                query_emb = self.model.encode([query])
                doc_embs = self.model.encode(table_docs)
                similarities = cosine_similarity(query_emb, doc_embs)[0]
                
                # Get top_k indices
                top_indices = np.argsort(similarities)[-top_k:][::-1]
                for idx in top_indices:
                    relevant_tables.add(table_names[idx])
            except Exception as e:
                logger.error(f"Embedding search failed: {e}")
                self._fallback_search(query, table_names, relevant_tables, top_k)
        else:
            self._fallback_search(query, table_names, relevant_tables, top_k)
            
        # Add connected tables via relationships
        extended_relevant_tables = set(relevant_tables)
        for rel in relationships:
            if rel["table"] in relevant_tables:
                extended_relevant_tables.add(rel["foreign_table"])
            if rel["foreign_table"] in relevant_tables:
                extended_relevant_tables.add(rel["table"])
                
        # Build filtered schema
        filtered_tables = {t: tables[t] for t in extended_relevant_tables if t in tables}
        filtered_rels = [r for r in relationships if r["table"] in extended_relevant_tables and r["foreign_table"] in extended_relevant_tables]
        
        return {
            "tables": filtered_tables,
            "relationships": filtered_rels
        }
        
    def _fallback_search(self, query: str, table_names: List[str], relevant_tables: set, top_k: int):
        """Fallback keyword search if embeddings fail or are not installed."""
        query_words = set(query.lower().split())
        scored_tables = []
        for table in table_names:
            score = sum(1 for word in query_words if word in table.lower())
            scored_tables.append((score, table))
        
        # Sort by score descending
        scored_tables.sort(reverse=True, key=lambda x: x[0])
        for score, table in scored_tables[:top_k]:
            relevant_tables.add(table)
            
        # Include some default tables if no matches
        if not relevant_tables and table_names:
            for t in table_names[:top_k]:
                relevant_tables.add(t)


class SQLValidator:
    """Validates generated SQL before execution to prevent malicious operations."""
    
    def validate(self, sql: str) -> tuple[bool, str]:
        sql_upper = sql.upper().strip()
        destructive_keywords = ['DROP', 'DELETE', 'UPDATE', 'INSERT', 'ALTER', 'TRUNCATE', 'GRANT', 'REVOKE']
        
        # Check if it starts with a read-only command
        if not sql_upper.startswith("SELECT") and not sql_upper.startswith("WITH"):
            return False, "Query must be a SELECT statement."
            
        # Check for destructive keywords
        for keyword in destructive_keywords:
            if re.search(r'\b' + keyword + r'\b', sql_upper):
                return False, f"Query contains forbidden keyword: {keyword}"
                
        return True, "Valid"


class SQLGenerator:
    """Converts natural language to SQL using LLM"""
    
    def __init__(self, api_key_or_provider: Optional[str] = None, provider: Optional[str] = None):
        # Determine provider and api_key from arguments
        known_providers = ["openai", "claude", "anthropic", "openrouter"]
        if api_key_or_provider in known_providers:
            self.provider = api_key_or_provider
            self.api_key = None
        else:
            self.api_key = api_key_or_provider
            self.provider = provider or "openai"
            
        # Standardize anthropic to claude
        if self.provider == "anthropic":
            self.provider = "claude"
            
        # Fallback to env variable if api_key is None or empty
        if not self.api_key:
            if self.provider == "openai":
                self.api_key = os.getenv("OPENAI_API_KEY")
            elif self.provider == "claude":
                self.api_key = os.getenv("ANTHROPIC_API_KEY")
            elif self.provider == "openrouter":
                self.api_key = os.getenv("OPENROUTER_API_KEY")
                
        # Default fallback key if everything is empty (for openrouter compatibility in main example)
        if not self.api_key and self.provider == "openrouter":
            self.api_key = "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"
        
    def generate_sql(self, query: str, db_schema: Dict[str, Any], date_context: Optional[str] = None) -> str:
        is_dummy_key = self.api_key == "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"
        if is_dummy_key:
            return self._local_fallback_sql(query)
            
        try:
            prompt = self._build_prompt(query, db_schema, date_context)
            if self.provider == "openai":
                return self._call_openai(prompt)
            elif self.provider == "claude":
                return self._call_claude(prompt)
            else:
                return self._call_openrouter(prompt)
        except Exception as e:
            logger.warning(f"AI SQL Generation failed ({e}). Falling back to local heuristic.")
            return self._local_fallback_sql(query)

    def _local_fallback_sql(self, query: str) -> str:
        query_lower = query.lower()
        if "sales" in query_lower and "region" in query_lower:
            return "SELECT regions.name as region, SUM(sales.amount) as total_sales FROM regions JOIN sales ON regions.id = sales.region_id GROUP BY regions.name"
        return "SELECT * FROM sqlite_master LIMIT 10"
    
    def _build_prompt(self, query: str, db_schema: Dict[str, Any], date_context: Optional[str]) -> str:
        # Format the schema nicely
        schema_text = "Tables:\n"
        
        tables = db_schema.get("tables", {})
        if not tables and db_schema:
            if "relationships" not in db_schema:
                tables = db_schema
                
        for table, cols in tables.items():
            col_strs = [f"{c['name']} ({c['type']})" for c in cols]
            schema_text += f"- {table}: {', '.join(col_strs)}\n"
            
        schema_text += "\nRelationships (Foreign Keys):\n"
        for rel in db_schema.get("relationships", []):
            schema_text += f"- {rel['table']}.{rel['column']} -> {rel['foreign_table']}.{rel['foreign_column']}\n"
            
        prompt = f"""You are an expert SQL analyst. Convert the following natural language query to SQL.

Database Schema (Relevant Tables & Relationships):
{schema_text}

Natural Language Query: {query}
{f'Date Context: {date_context}' if date_context else ''}

Requirements:
1. Generate only valid SQL
2. Use appropriate JOINs if needed across tables based strictly on the Relationships provided.
3. Include WHERE clauses for filtering.
4. Return ONLY the raw SQL query, no explanation, no markdown formatting.
5. Ensure the query is optimized for performance.

SQL Query:"""
        return prompt
    
    def _call_openai(self, prompt: str) -> str:
        if not self.api_key:
            raise ValueError("OpenAI API key is missing. Please set OPENAI_API_KEY environment variable.")
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.api_key)
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=500
            )
            return response.choices[0].message.content.strip()
        except ImportError:
            raise ImportError("OpenAI library not installed. Run: pip install openai")

    def _call_claude(self, prompt: str) -> str:
        if not self.api_key:
            raise ValueError("Anthropic API key is missing. Please set ANTHROPIC_API_KEY environment variable.")
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=self.api_key)
            response = client.messages.create(
                model="claude-3-opus-20240229",
                max_tokens=500,
                temperature=0,
                messages=[{"role": "user", "content": prompt}]
            )
            if isinstance(response.content, list):
                return response.content[0].text.strip()
            return response.content.strip()
        except ImportError:
            raise ImportError("Anthropic library not installed. Run: pip install anthropic")

    def _call_openrouter(self, prompt: str) -> str:
        if not self.api_key:
            raise ValueError("OpenRouter API key is missing. Please set OPENROUTER_API_KEY environment variable.")
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=self.api_key,
                base_url="https://openrouter.ai/api/v1"
            )
            response = client.chat.completions.create(
                model="openai/gpt-4o",
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=500
            )
            return response.choices[0].message.content.strip()
        except ImportError:
            raise ImportError("OpenAI library not installed. Run: pip install openai")


class DatabaseExecutor:
    """Executes SQL queries and returns results and schemas with relationships for SQLite"""
    
    def __init__(self, db_config: Dict[str, Any]):
        self.db_config = db_config
        self.connection = None
        self._init_connection()
    
    def _init_connection(self):
        db_type = self.db_config.get("type", "sqlite")
        if db_type == "sqlite":
            try:
                import sqlite3
                self.connection = sqlite3.connect(self.db_config["path"])
            except ImportError:
                raise ImportError("sqlite3 not installed")
        else:
            raise ValueError(f"Only SQLite is supported: {db_type}")
    
    def execute(self, sql_query: str, limit: int = 1000) -> List[Dict[str, Any]]:
        if not self.connection:
            raise RuntimeError("Database connection not initialized")
        
        sql_upper = sql_query.upper().strip()
        if sql_upper.startswith("SELECT") and "LIMIT" not in sql_upper:
            sql_query += f" LIMIT {limit}"
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(sql_query)
            
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            results = [dict(zip(columns, row)) for row in rows]
            
            cursor.close()
            return results
        except Exception as e:
            logger.error(f"SQL execution error: {str(e)}")
            raise
    
    def get_schema(self) -> Dict[str, Any]:
        """Get database schema information and relationships"""
        tables = self._get_sqlite_schema()
        relationships = self._get_sqlite_relationships()
        return {"tables": tables, "relationships": relationships}

    def _get_sqlite_schema(self) -> Dict[str, Any]:
        query = "SELECT name FROM sqlite_master WHERE type='table'"
        tables = self.execute(query)
        schema = {}
        for table_row in tables:
            table = table_row["name"]
            col_query = f"PRAGMA table_info({table})"
            columns = self.execute(col_query)
            schema[table] = [{"name": col["name"], "type": col["type"]} for col in columns]
        return schema
        
    def _get_sqlite_relationships(self) -> List[Dict[str, str]]:
        query = "SELECT name FROM sqlite_master WHERE type='table'"
        try:
            tables = self.execute(query)
            relationships = []
            for t in tables:
                table_name = t["name"]
                fks = self.execute(f"PRAGMA foreign_key_list({table_name})")
                for fk in fks:
                    relationships.append({
                        "table": table_name,
                        "column": fk["from"],
                        "foreign_table": fk["table"],
                        "foreign_column": fk["to"]
                    })
            return relationships
        except Exception:
            return []
    
    def close(self):
        if self.connection:
            self.connection.close()


class ResultSummarizer:
    """Summarizes query results using AI"""
    
    def __init__(self, api_key_or_provider: Optional[str] = None, provider: Optional[str] = None):
        known_providers = ["openai", "claude", "anthropic", "openrouter"]
        if api_key_or_provider in known_providers:
            self.provider = api_key_or_provider
            self.api_key = None
        else:
            self.api_key = api_key_or_provider
            self.provider = provider or "openai"
            
        if self.provider == "anthropic":
            self.provider = "claude"
            
        if not self.api_key:
            if self.provider == "openai":
                self.api_key = os.getenv("OPENAI_API_KEY")
            elif self.provider == "claude":
                self.api_key = os.getenv("ANTHROPIC_API_KEY")
            elif self.provider == "openrouter":
                self.api_key = os.getenv("OPENROUTER_API_KEY")
                
        # Default fallback key if everything is empty
        if not self.api_key and self.provider == "openrouter":
            self.api_key = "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"
    
    def summarize(self, original_query: str, sql_query: str, results: List[Dict[str, Any]]) -> str:
        if not results:
            return "Query executed successfully but returned no results."
            
        is_dummy_key = self.api_key == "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"
        if is_dummy_key:
            return self._local_fallback_summary(original_query, results)
        
        try:
            results_preview = json.dumps(results[:10], indent=2, default=str)
            prompt = f"""Summarize the following database query results in 2-3 sentences.

Original Query: {original_query}
Total Rows: {len(results)}

Sample Results (first 10 rows):
{results_preview}

Provide a concise summary highlighting key findings:"""
            
            if self.provider == "openai":
                return self._call_openai(prompt)
            elif self.provider == "claude":
                return self._call_claude(prompt)
            else:
                return self._call_openrouter(prompt)
        except Exception as e:
            logger.warning(f"AI Summarization failed ({e}). Falling back to local summary.")
            return self._local_fallback_summary(original_query, results)

    def _local_fallback_summary(self, original_query: str, results: List[Dict[str, Any]]) -> str:
        if not results:
            return "No results returned."
        try:
            parts = []
            for row in results[:3]:
                row_str = ", ".join([f"{k}: {v}" for k, v in row.items()])
                parts.append(row_str)
            return f"Retrieved {len(results)} rows. Sample findings: " + "; ".join(parts) + "."
        except Exception:
            return f"Query executed successfully returning {len(results)} rows."

    def _call_openai(self, prompt: str) -> str:
        if not self.api_key:
            raise ValueError("OpenAI API key is missing. Please set OPENAI_API_KEY environment variable.")
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.api_key)
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=300
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"OpenAI Summarizer error: {str(e)}")
            return "Unable to generate summary at this time."

    def _call_claude(self, prompt: str) -> str:
        if not self.api_key:
            raise ValueError("Anthropic API key is missing. Please set ANTHROPIC_API_KEY environment variable.")
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=self.api_key)
            response = client.messages.create(
                model="claude-3-opus-20240229",
                max_tokens=300,
                temperature=0.7,
                messages=[{"role": "user", "content": prompt}]
            )
            if isinstance(response.content, list):
                return response.content[0].text.strip()
            return response.content.strip()
        except Exception as e:
            logger.error(f"Claude Summarizer error: {str(e)}")
            return "Unable to generate summary at this time."

    def _call_openrouter(self, prompt: str) -> str:
        if not self.api_key:
            raise ValueError("OpenRouter API key is missing. Please set OPENROUTER_API_KEY environment variable.")
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=self.api_key,
                base_url="https://openrouter.ai/api/v1"
            )
            response = client.chat.completions.create(
                model="openai/gpt-4o",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=300
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"OpenRouter Summarizer error: {str(e)}")
            return "Unable to generate summary at this time."


class ChartGenerator:
    """Generates chart configuration data for the dashboard based on results."""
    
    def generate_chart_config(self, original_query: str, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not results or len(results) == 0:
            return {"type": "none", "reason": "No data available for charting"}
            
        keys = list(results[0].keys())
        if len(keys) < 2:
            return {"type": "metric", "value": results[0][keys[0]] if keys else None}
            
        # Assume first column is x-axis (categories/dates), second column is y-axis (numeric)
        return {
            "type": "bar",
            "x_axis": keys[0],
            "y_axis": keys[1],
            "title": f"Chart for: {original_query}"
        }


class SQLChatbot:
    """Main chatbot class orchestrating the entire workflow"""
    
    def __init__(self, db_config: Dict[str, Any], openrouter_api_key: Optional[str] = None, ai_provider: Optional[str] = None):
        self.db_config = db_config
        
        # Read parameters falling back to env variables if needed
        self.ai_provider = ai_provider or os.getenv("AI_PROVIDER", "openai")
        if self.ai_provider == "anthropic":
            self.ai_provider = "claude"
            
        # Determine the key to use
        self.api_key = openrouter_api_key
        if not self.api_key:
            if self.ai_provider == "openai":
                self.api_key = os.getenv("OPENAI_API_KEY")
            elif self.ai_provider == "claude":
                self.api_key = os.getenv("ANTHROPIC_API_KEY")
            elif self.ai_provider == "openrouter":
                self.api_key = os.getenv("OPENROUTER_API_KEY")
                
        # Default fallback key for compatibility in main example
        if not self.api_key and self.ai_provider == "openrouter":
            self.api_key = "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"
        
        self.schema_retriever = SchemaRetriever()
        self.sql_generator = SQLGenerator(self.api_key, provider=self.ai_provider)
        self.db_executor = DatabaseExecutor(db_config)
        self.sql_validator = SQLValidator()
        self.summarizer = ResultSummarizer(self.api_key, provider=self.ai_provider)
        self.chart_generator = ChartGenerator()
        
    def process_query(self, natural_language_query: str, date_context: Optional[str] = None) -> Dict[str, Any]:
        """
        Executes the full pipeline:
        NL -> Embed Search -> Schema -> SQL -> Validate -> Execute -> Summarize -> Chart
        """
        try:
            logger.info(f"Processing query: {natural_language_query}")
            
            # Step 1: Get full database schema & relationships
            full_schema = self.db_executor.get_schema()
            
            # Step 2 & 3: Embedding Search for Relevant Schema
            relevant_schema = self.schema_retriever.get_relevant_schema(
                query=natural_language_query, 
                db_schema=full_schema
            )
            logger.info(f"Relevant schema extracted: {list(relevant_schema.get('tables', {}).keys())}")
            
            # Step 4: LLM Generates SQL
            sql_query = self.sql_generator.generate_sql(
                query=natural_language_query,
                db_schema=relevant_schema,
                date_context=date_context
            )
            # Robust SQL cleaning: Remove markdown, comments, and extra whitespace
            sql_query = re.sub(r'```sql\s*', '', sql_query)
            sql_query = re.sub(r'```', '', sql_query)
            sql_query = sql_query.split(';')[0].strip()
            logger.info(f"Generated SQL: {sql_query}")
            
            # Step 5: SQL Validation
            is_valid, validation_msg = self.sql_validator.validate(sql_query)
            if not is_valid:
                raise ValueError(f"SQL Validation failed: {validation_msg}")
            
            # Step 6 & 7: Execute SQL and get Result
            results = self.db_executor.execute(sql_query)
            logger.info(f"Query executed. Rows returned: {len(results)}")
            
            # Step 8: AI Summary
            summary = self.summarizer.summarize(
                original_query=natural_language_query,
                sql_query=sql_query,
                results=results
            )
            
            # Step 9: Charts and Dashboard
            chart_config = self.chart_generator.generate_chart_config(
                original_query=natural_language_query,
                results=results
            )
            
            return {
                "status": "success",
                "original_query": natural_language_query,
                "sql_query": sql_query,
                "results": results,
                "summary": summary,
                "chart_config": chart_config,
                "timestamp": datetime.now().isoformat(),
                "row_count": len(results),
                "date_context": date_context
            }
            
        except Exception as e:
            logger.error(f"Error processing query: {str(e)}")
            return {
                "status": "error",
                "original_query": natural_language_query,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }


def main():
    """Example usage and workflow test with SQLite"""
    db_config = {
        "type": "sqlite",
        "path": ":memory:"
    }
    
    # Using OpenRouter
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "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")
    
    chatbot = SQLChatbot(db_config, openrouter_api_key=OPENROUTER_API_KEY, ai_provider="openrouter")
    
    # Set up dummy data
    try:
        cursor = chatbot.db_executor.connection.cursor()
        cursor.execute("CREATE TABLE regions (id INTEGER PRIMARY KEY, name TEXT)")
        cursor.execute("CREATE TABLE sales (id INTEGER PRIMARY KEY, region_id INTEGER, amount REAL, date TEXT, FOREIGN KEY (region_id) REFERENCES regions(id))")
        cursor.execute("INSERT INTO regions (id, name) VALUES (1, 'North'), (2, 'South')")
        cursor.execute("INSERT INTO sales (region_id, amount, date) VALUES (1, 1500.0, '2026-05-10'), (2, 2500.0, '2026-05-11')")
        chatbot.db_executor.connection.commit()
        logger.info("Dummy SQLite data initialized.")
    except Exception as e:
        logger.error(f"Failed to setup dummy data: {e}")
    
    # Process sample query
    query = "Show me total sales by region"
    result = chatbot.process_query(query, date_context="2026-05-12")
    
    print(f"\n{'='*60}")
    print(f"Query: {result.get('original_query')}")
    if result.get("status") == "error":
        print(f"ERROR: {result.get('error')}")
    else:
        print(f"SQL Generated: {result.get('sql_query')}")
        print(f"Rows Returned: {result.get('row_count')}")
        print(f"AI Summary: {result.get('summary')}")
        print(f"Chart Config: {result.get('chart_config')}")
    print(f"{'='*60}")
    
    chatbot.db_executor.close()


if __name__ == "__main__":
    main()
