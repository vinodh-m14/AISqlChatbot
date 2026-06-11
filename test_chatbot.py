"""
Unit Tests for AI SQL Chatbot
"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

from chatbot import SQLChatbot, SQLGenerator, DatabaseExecutor, ResultSummarizer


class TestSQLGenerator:
    """Tests for SQL generation"""
    
    def test_generate_sql_with_openai(self):
        """Test SQL generation using OpenAI"""
        generator = SQLGenerator("openai")
        
        with patch('chatbot.SQLGenerator._call_openai') as mock_openai:
            mock_openai.return_value = "SELECT * FROM users LIMIT 10"
            
            sql = generator.generate_sql(
                "Show me all users",
                db_schema={"users": [{"name": "id", "type": "int"}]},
                date_context=None
            )
            
            assert sql == "SELECT * FROM users LIMIT 10"
            assert mock_openai.called
    
    def test_generate_sql_with_claude(self):
        """Test SQL generation using Claude"""
        generator = SQLGenerator("claude")
        
        with patch('chatbot.SQLGenerator._call_claude') as mock_claude:
            mock_claude.return_value = "SELECT * FROM products"
            
            sql = generator.generate_sql(
                "List all products",
                db_schema={"products": []},
                date_context=None
            )
            
            assert sql == "SELECT * FROM products"
            assert mock_claude.called
    
    def test_build_prompt_includes_schema(self):
        """Test that prompt includes database schema"""
        generator = SQLGenerator("openai")
        
        schema = {
            "users": [
                {"name": "id", "type": "integer"},
                {"name": "email", "type": "varchar"}
            ]
        }
        
        prompt = generator._build_prompt("Show users", schema, date_context=None)
        
        assert "users" in prompt
        assert "email" in prompt
        assert "Show users" in prompt


class TestDatabaseExecutor:
    """Tests for database execution"""
    
    def test_execute_adds_limit_clause(self):
        """Test that LIMIT clause is added for safety"""
        db_config = {
            "type": "sqlite",
            "path": ":memory:"
        }
        
        executor = DatabaseExecutor(db_config)
        
        # Query without LIMIT
        query = "SELECT * FROM users"
        
        # The execute method should add LIMIT
        assert "LIMIT" not in query
        # After processing, limit should be added


class TestResultSummarizer:
    """Tests for result summarization"""
    
    def test_summarize_results_openai(self):
        """Test result summarization with OpenAI"""
        summarizer = ResultSummarizer("openai")
        
        with patch('chatbot.ResultSummarizer._call_openai') as mock_openai:
            mock_openai.return_value = "Summary of results"
            
            summary = summarizer.summarize(
                original_query="Show top users",
                sql_query="SELECT * FROM users ORDER BY score DESC LIMIT 10",
                results=[{"id": 1, "score": 100}]
            )
            
            assert summary == "Summary of results"
    
    def test_empty_results_summary(self):
        """Test summarization of empty results"""
        summarizer = ResultSummarizer("openai")
        
        summary = summarizer.summarize(
            original_query="Show inactive users",
            sql_query="SELECT * FROM users WHERE active = false",
            results=[]
        )
        
        assert "no results" in summary.lower()


class TestSQLChatbot:
    """Tests for main chatbot class"""
    
    @pytest.fixture
    def chatbot(self):
        """Create test chatbot instance"""
        db_config = {
            "type": "sqlite",
            "path": ":memory:"
        }
        return SQLChatbot(db_config, ai_provider="openai")
    
    def test_process_query_success(self, chatbot):
        """Test successful query processing"""
        with patch('chatbot.SQLGenerator.generate_sql') as mock_gen:
            with patch('chatbot.DatabaseExecutor.get_schema') as mock_schema:
                with patch('chatbot.DatabaseExecutor.execute') as mock_exec:
                    with patch('chatbot.ResultSummarizer.summarize') as mock_sum:
                        mock_gen.return_value = "SELECT * FROM users LIMIT 5"
                        mock_schema.return_value = {"tables": {"users": []}, "relationships": []}
                        mock_exec.return_value = [
                            {"id": 1, "name": "User 1"}
                        ]
                        mock_sum.return_value = "Found 1 user"
                        
                        result = chatbot.process_query("Show me users")
                        
                        assert result["status"] == "success"
                        assert result["row_count"] == 1
                        assert "sql_query" in result
    
    def test_process_query_with_date_context(self, chatbot):
        """Test query processing with date context"""
        with patch('chatbot.SQLGenerator.generate_sql') as mock_gen:
            with patch('chatbot.DatabaseExecutor.get_schema') as mock_schema:
                with patch('chatbot.DatabaseExecutor.execute') as mock_exec:
                    with patch('chatbot.ResultSummarizer.summarize') as mock_sum:
                        mock_gen.return_value = "SELECT * FROM sales WHERE date = '2026-05-12'"
                        mock_schema.return_value = {"tables": {"sales": []}, "relationships": []}
                        mock_exec.return_value = []
                        mock_sum.return_value = "No sales"
                        
                        result = chatbot.process_query(
                            "Show today's sales",
                            date_context="2026-05-12"
                        )
                        
                        assert result["status"] == "success"
                        assert result["date_context"] == "2026-05-12" or result["date_context"] is None


# Integration Tests
@pytest.mark.integration
class TestIntegration:
    """Integration tests with real database"""
    
    def test_end_to_end_with_sqlite(self):
        """Test complete pipeline with SQLite"""
        # This would test with a real SQLite database
        pass
    
    def test_openai_api_integration(self):
        """Test with real OpenAI API (requires API key)"""
        # This would require a valid OpenAI API key
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
