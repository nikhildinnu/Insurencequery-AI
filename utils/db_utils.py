# utils/db_utils.py
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import List, Dict, Any, Optional
from datetime import datetime
from decimal import Decimal
import json


class DatabaseConnection:
    """Manages PostgreSQL database connections."""
    
    def __init__(self):
        self.host = os.getenv("DB_HOST", "localhost")
        self.user = os.getenv("DB_USER")
        self.password = os.getenv("DB_PASSWORD")
        self.database = os.getenv("DB_NAME")
        self.port = int(os.getenv("DB_PORT", 5432))
        self.conn = None
    
    def connect(self):
        """Establish database connection."""
        try:
            self.conn = psycopg2.connect(
                host=self.host,
                user=self.user,
                password=self.password,
                database=self.database,
                port=self.port,
                connect_timeout=5
            )
            # optional: set autocommit False (we explicitly commit in execute_update)
            # self.conn.autocommit = False
            print(f"✅ Database connected: {self.database}@{self.host}")
            return self.conn
        except psycopg2.Error as e:
            print(f"❌ Database connection error: {str(e)}")
            raise
    
    def disconnect(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None
            print("✅ Database disconnected")
    
    def get_cursor(self):
        """Get a database cursor with dict results."""
        if not self.conn:
            self.connect()
        return self.conn.cursor(cursor_factory=RealDictCursor)
    
    def execute_query(self, query: str, params: tuple = None) -> List[Dict]:
        """
        Execute a SELECT query and return results as list of dicts.
        
        Args:
            query: SQL query string with %s placeholders
            params: Query parameters as tuple
        
        Returns:
            List of result rows as dictionaries
        """
        try:
            cursor = self.get_cursor()
            cursor.execute(query, params or ())
            results = cursor.fetchall()
            cursor.close()
            return [dict(row) for row in results]
        except psycopg2.Error as e:
            print(f"❌ Query execution error: {str(e)}")
            raise
    
    def execute_update(self, query: str, params: tuple = None) -> int:
        """
        Execute INSERT/UPDATE/DELETE query.
        
        Args:
            query: SQL query string with %s placeholders
            params: Query parameters as tuple
        
        Returns:
            Number of rows affected
        """
        try:
            cursor = self.get_cursor()
            cursor.execute(query, params or ())
            self.conn.commit()
            affected = cursor.rowcount
            cursor.close()
            print(f"✅ Query executed: {affected} rows affected")
            return affected
        except psycopg2.Error as e:
            if self.conn:
                self.conn.rollback()
            print(f"❌ Update error: {str(e)}")
            raise


class DatabaseQueries:
    """Pre-built queries for insurance data."""
    
    @staticmethod
    def serialize_value(value: Any) -> Any:
        """Convert DB types to JSON-serializable types."""
        if value is None:
            return None
        elif isinstance(value, datetime):
            return value.isoformat()
        elif isinstance(value, Decimal):
            return float(value)
        elif isinstance(value, bytes):
            return value.decode('utf-8', errors='ignore')
        else:
            return value
    
    @staticmethod
    def serialize_row(row: Dict) -> Dict:
        """Serialize a database row for JSON output."""
        if not row:
            return {}
        return {k: DatabaseQueries.serialize_value(v) for k, v in row.items()}
    
    @staticmethod
    def serialize_rows(rows: List[Dict]) -> List[Dict]:
        """Serialize multiple database rows for JSON output."""
        return [DatabaseQueries.serialize_row(row) for row in rows]
    
    # ========== CLAIM QUERIES ==========
    
    @staticmethod
    def get_claim_by_number(db: DatabaseConnection, claim_number: str) -> Dict:
        """
        Fetch single claim by claim number.
        """
        query = """
            SELECT 
                claim_number,
                policy_number,
                customer_id,
                claim_date,
                claim_amount,
                claim_status,
                description,
                settled_date,
                created_at,
                updated_at
            FROM claims
            WHERE claim_number = %s
            LIMIT 1
        """
        results = db.execute_query(query, (claim_number,))
        return DatabaseQueries.serialize_row(results[0]) if results else {}
    
    @staticmethod
    def get_claims_by_customer(db: DatabaseConnection, customer_id: str) -> List[Dict]:
        """
        Fetch all claims for a customer.
        """
        query = """
            SELECT 
                claim_number,
                policy_number,
                claim_date,
                claim_amount,
                claim_status,
                settled_date
            FROM claims
            WHERE customer_id = %s
            ORDER BY claim_date DESC
        """
        results = db.execute_query(query, (customer_id,))
        return DatabaseQueries.serialize_rows(results)
    
    @staticmethod
    def get_claims_by_policy(db: DatabaseConnection, policy_number: str) -> List[Dict]:
        """
        Fetch all claims for a policy.
        """
        query = """
            SELECT 
                claim_number,
                customer_id,
                claim_date,
                claim_amount,
                claim_status,
                description,
                settled_date
            FROM claims
            WHERE policy_number = %s
            ORDER BY claim_date DESC
        """
        results = db.execute_query(query, (policy_number,))
        return DatabaseQueries.serialize_rows(results)
    
    @staticmethod
    def get_open_claims(db: DatabaseConnection, days: int = 30) -> List[Dict]:
        """
        Fetch open claims from last N days.
        """
        # Use interval with cast to avoid SQL injection issues — days is an integer parameter
        query = """
            SELECT 
                claim_number,
                policy_number,
                customer_id,
                claim_date,
                claim_amount,
                claim_status
            FROM claims
            WHERE claim_status != 'settled'
                AND claim_date >= NOW() - INTERVAL '%s days'
            ORDER BY claim_date DESC
        """
        results = db.execute_query(query, (str(days),))
        return DatabaseQueries.serialize_rows(results)
    
    @staticmethod
    def get_claim_statistics(db: DatabaseConnection) -> Dict:
        """
        Get claim statistics and summaries.
        """
        query = """
            SELECT 
                COUNT(*) as total_claims,
                SUM(CASE WHEN claim_status = 'settled' THEN 1 ELSE 0 END) as settled_claims,
                SUM(CASE WHEN claim_status != 'settled' THEN 1 ELSE 0 END) as open_claims,
                SUM(claim_amount) as total_claimed_amount,
                AVG(claim_amount) as avg_claim_amount,
                MAX(claim_amount) as max_claim_amount
            FROM claims
        """
        results = db.execute_query(query)
        return DatabaseQueries.serialize_row(results[0]) if results else {}
    
    # ========== POLICY QUERIES ==========
    
    @staticmethod
    def get_policy_by_number(db: DatabaseConnection, policy_number: str) -> Dict:
        """
        Fetch single policy by policy number.
        """
        query = """
            SELECT 
                policy_number,
                customer_id,
                policy_type,
                status,
                start_date,
                end_date,
                premium_amount,
                deductible,
                coverage_amount,
                created_at,
                updated_at
            FROM policies
            WHERE policy_number = %s
            LIMIT 1
        """
        results = db.execute_query(query, (policy_number,))
        return DatabaseQueries.serialize_row(results[0]) if results else {}
    
    @staticmethod
    def get_policies_by_customer(db: DatabaseConnection, customer_id: str) -> List[Dict]:
        """
        Fetch all policies for a customer.
        """
        query = """
            SELECT 
                policy_number,
                policy_type,
                status,
                start_date,
                end_date,
                premium_amount,
                coverage_amount,
                deductible
            FROM policies
            WHERE customer_id = %s
            ORDER BY start_date DESC
        """
        results = db.execute_query(query, (customer_id,))
        return DatabaseQueries.serialize_rows(results)
    
    @staticmethod
    def get_active_policies(db: DatabaseConnection) -> List[Dict]:
        """
        Fetch all active policies.
        """
        query = """
            SELECT 
                policy_number,
                customer_id,
                policy_type,
                status,
                start_date,
                end_date,
                premium_amount,
                coverage_amount
            FROM policies
            WHERE status = 'active'
                AND end_date > NOW()
            ORDER BY start_date DESC
        """
        results = db.execute_query(query)
        return DatabaseQueries.serialize_rows(results)
    
    @staticmethod
    def get_expiring_policies(db: DatabaseConnection, days: int = 30) -> List[Dict]:
        """
        Fetch policies expiring within N days.
        """
        query = """
            SELECT 
                policy_number,
                customer_id,
                policy_type,
                status,
                end_date,
                premium_amount,
                coverage_amount
            FROM policies
            WHERE status = 'active'
                AND end_date BETWEEN NOW() AND NOW() + INTERVAL '%s days'
            ORDER BY end_date ASC
        """
        results = db.execute_query(query, (str(days),))
        return DatabaseQueries.serialize_rows(results)
    
    @staticmethod
    def get_policies_by_type(db: DatabaseConnection, policy_type: str) -> List[Dict]:
        """
        Fetch all policies of a specific type.
        """
        query = """
            SELECT 
                policy_number,
                customer_id,
                policy_type,
                status,
                start_date,
                end_date,
                premium_amount,
                coverage_amount
            FROM policies
            WHERE policy_type = %s
            ORDER BY start_date DESC
        """
        results = db.execute_query(query, (policy_type,))
        return DatabaseQueries.serialize_rows(results)
    
    @staticmethod
    def get_policy_statistics(db: DatabaseConnection) -> Dict:
        """
        Get policy statistics and summaries.
        """
        query = """
            SELECT 
                COUNT(*) as total_policies,
                COUNT(CASE WHEN status = 'active' THEN 1 END) as active_policies,
                COUNT(CASE WHEN status = 'inactive' THEN 1 END) as inactive_policies,
                SUM(premium_amount) as total_premiums,
                AVG(premium_amount) as avg_premium,
                SUM(coverage_amount) as total_coverage
            FROM policies
        """
        results = db.execute_query(query)
        return DatabaseQueries.serialize_row(results[0]) if results else {}
    
    # ========== CUSTOMER QUERIES ==========
    
    @staticmethod
    def get_customer_by_id(db: DatabaseConnection, customer_id: str) -> Dict:
        """
        Fetch single customer by ID.
        """
        query = """
            SELECT 
                customer_id,
                first_name,
                last_name,
                email,
                phone,
                address,
                city,
                state,
                zip_code,
                account_status,
                created_at,
                updated_at
            FROM customers
            WHERE customer_id = %s
            LIMIT 1
        """
        results = db.execute_query(query, (customer_id,))
        return DatabaseQueries.serialize_row(results[0]) if results else {}
    
    @staticmethod
    def get_customer_by_email(db: DatabaseConnection, email: str) -> Dict:
        """
        Fetch customer by email address.
        """
        query = """
            SELECT 
                customer_id,
                first_name,
                last_name,
                email,
                phone,
                account_status
            FROM customers
            WHERE email = %s
            LIMIT 1
        """
        results = db.execute_query(query, (email,))
        return DatabaseQueries.serialize_row(results[0]) if results else {}
    
    @staticmethod
    def search_customers(db: DatabaseConnection, search_term: str) -> List[Dict]:
        """
        Search customers by name or email.
        """
        query = """
            SELECT 
                customer_id,
                first_name,
                last_name,
                email,
                phone,
                account_status
            FROM customers
            WHERE LOWER(first_name) LIKE LOWER(%s)
                OR LOWER(last_name) LIKE LOWER(%s)
                OR LOWER(email) LIKE LOWER(%s)
            ORDER BY first_name, last_name
        """
        search_pattern = f"%{search_term}%"
        results = db.execute_query(query, (search_pattern, search_pattern, search_pattern))
        return DatabaseQueries.serialize_rows(results)
    
    @staticmethod
    def get_customers_with_open_claims(db: DatabaseConnection) -> List[Dict]:
        """
        Fetch customers who have open claims.
        Returns customer info + open_claims_count
        """
        query = """
            SELECT
                c.customer_id,
                c.first_name,
                c.last_name,
                c.email,
                COUNT(cl.claim_number) as open_claims_count
            FROM customers c
            JOIN claims cl ON c.customer_id = cl.customer_id
            WHERE cl.claim_status != 'settled'
            GROUP BY c.customer_id, c.first_name, c.last_name, c.email
            ORDER BY open_claims_count DESC
        """
        results = db.execute_query(query)
        return DatabaseQueries.serialize_rows(results)
    
    # ========== COMBINED / JOINED QUERIES ==========
    
    @staticmethod
    def get_customer_with_claims(db: DatabaseConnection, customer_id: str) -> Dict:
        """
        Fetch customer record and include their policies and claims (summary).
        Returns a dict: { customer: {...}, policies: [...], claims: [...] }
        """
        customer = DatabaseQueries.get_customer_by_id(db, customer_id)
        policies = DatabaseQueries.get_policies_by_customer(db, customer_id)
        claims = DatabaseQueries.get_claims_by_customer(db, customer_id)
        return {
            "customer": customer,
            "policies": policies,
            "claims": claims
        }
    
    @staticmethod
    def get_policy_with_claims_and_customer(db: DatabaseConnection, policy_number: str) -> Dict:
        """
        Fetch a policy together with its customer and recent claims.
        """
        # policy
        policy = DatabaseQueries.get_policy_by_number(db, policy_number)
        if not policy:
            return {}
    
        # customer (policy may have customer_id)
        customer_id = policy.get("customer_id")
        customer = DatabaseQueries.get_customer_by_id(db, customer_id) if customer_id else {}
    
        # claims (all claims for that policy)
        claims = DatabaseQueries.get_claims_by_policy(db, policy_number)
    
        return {
            "policy": policy,
            "customer": customer,
            "claims": claims
        }
    
    @staticmethod
    def find_by_identifier(db: DatabaseConnection, identifier: str) -> Dict:
        """
        Helper: accept either a claim_number (starting with 'CLM') or policy_number (starting with 'POL')
        and return a standard combined JSON structure with relevant info.
        """
        if not identifier or not isinstance(identifier, str):
            return {"error": "invalid identifier"}
    
        ident = identifier.strip()
        ident_up = ident.upper()
    
        if ident_up.startswith("CLM"):
            claim = DatabaseQueries.get_claim_by_number(db, ident)
            if not claim:
                return {"error": f"Claim {ident} not found"}
            # If claim contains policy_number, fetch policy & customer
            policy_number = claim.get("policy_number")
            policy = DatabaseQueries.get_policy_by_number(db, policy_number) if policy_number else {}
            customer = {}
            if policy:
                cid = policy.get("customer_id")
                if cid:
                    customer = DatabaseQueries.get_customer_by_id(db, cid)
            # return combined
            return {
                "claim": claim,
                "policy": policy,
                "customer": customer
            }
        else:
            # treat as policy
            policy = DatabaseQueries.get_policy_by_number(db, ident)
            if not policy:
                return {"error": f"Policy {ident} not found"}
            cid = policy.get("customer_id")
            customer = DatabaseQueries.get_customer_by_id(db, cid) if cid else {}
            claims = DatabaseQueries.get_claims_by_policy(db, ident)
            return {
                "policy": policy,
                "customer": customer,
                "claims": claims
            }
    
    # ========== UTILS ==========
    
    @staticmethod
    def to_json(obj: Any, pretty: bool = False) -> str:
        """Dump object to JSON using the serializer for rows."""
        def default(o):
            # fallback for non-serializable
            return DatabaseQueries.serialize_value(o)
    
        if pretty:
            return json.dumps(obj, default=default, indent=2, ensure_ascii=False)
        return json.dumps(obj, default=default, ensure_ascii=False)
