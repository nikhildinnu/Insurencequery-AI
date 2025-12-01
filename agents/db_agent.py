# agents/db_agent.py
import json
import os
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import TypedDict
from langchain.tools import tool
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI

# ---------- Tools for DB Agent ----------

@tool
def fetch_claims_by_number(claim_number: str) -> str:
    """Fetch claim details by claim number.
    Args:
        claim_number: The claim number (e.g., "CLM-2024-00001")
    """
    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME"),
            port=int(os.getenv("DB_PORT", 5432)),
            connect_timeout=5
        )
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT claim_number, policy_number, customer_id, claim_date,
                   claim_amount, claim_status, description, settled_date
            FROM claims
            WHERE claim_number = %s
        """, (claim_number,))
        row = cur.fetchone()
        cur.close()
        conn.close()

        if not row:
            return json.dumps({"error": f"Claim {claim_number} not found"})

        def serialize_value(v):
            if isinstance(v, datetime):
                return v.isoformat()
            try:
                from decimal import Decimal
                if isinstance(v, Decimal):
                    return float(v)
            except:
                pass
            return v

        result = {k: serialize_value(v) for k, v in dict(row).items()}
        return json.dumps(result)
    except Exception as e:
        return json.dumps({"error": f"Database error: {str(e)}"})


@tool
def fetch_policy_by_number(policy_number: str) -> str:
    """Fetch policy details by policy number."""
    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME"),
            port=int(os.getenv("DB_PORT", 5432)),
            connect_timeout=5
        )
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT policy_number, status, start_date, end_date,
                   deductible, coverage_amount, policy_type
            FROM policies
            WHERE policy_number = %s
        """, (policy_number,))
        row = cur.fetchone()
        cur.close()
        conn.close()

        if not row:
            return json.dumps({"error": f"Policy {policy_number} not found"})

        def serialize_value(v):
            if isinstance(v, datetime):
                return v.isoformat()
            try:
                from decimal import Decimal
                if isinstance(v, Decimal):
                    return float(v)
            except:
                pass
            return v

        result = {k: serialize_value(v) for k, v in dict(row).items()}
        return json.dumps(result)
    except Exception as e:
        return json.dumps({"error": f"Database error: {str(e)}"})


@tool
def fetch_customer_by_id(customer_id: str) -> str:
    """Fetch customer information by customer ID."""
    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME"),
            port=int(os.getenv("DB_PORT", 5432)),
            connect_timeout=5
        )
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT customer_id, first_name, last_name, email, phone,
                   address, account_status, created_date
            FROM customers
            WHERE customer_id = %s
        """, (customer_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()

        if not row:
            return json.dumps({"error": f"Customer {customer_id} not found"})

        def serialize_value(v):
            if isinstance(v, datetime):
                return v.isoformat()
            try:
                from decimal import Decimal
                if isinstance(v, Decimal):
                    return float(v)
            except:
                pass
            return v

        result = {k: serialize_value(v) for k, v in dict(row).items()}
        return json.dumps(result)
    except Exception as e:
        return json.dumps({"error": f"Database error: {str(e)}"})


def create_db_agent():
    """Create the database query agent."""
    model = ChatOpenAI(model="gpt-4o")
    agent = create_agent(
        model=model,
        tools=[
            fetch_claims_by_number,
            fetch_policy_by_number,
            fetch_customer_by_id,
        ],
        system_prompt="""You are a database agent. Your job is to fetch information from the 
        insurance database (claims, policies, customers). 
        Only return the raw data you fetch - do not interpret or summarize it.
        Return data as JSON."""
    )
    return agent