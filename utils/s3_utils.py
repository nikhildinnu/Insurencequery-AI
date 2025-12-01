# utils/s3_utils.py
import os
import boto3
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
import json
from botocore.exceptions import ClientError


class S3Connection:
    """Manages AWS S3 connections and operations."""

    def __init__(self):
        self.access_key = os.getenv("AWS_ACCESS_KEY_ID")
        self.secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
        self.region = os.getenv("AWS_REGION", "us-east-1")
        self.bucket = os.getenv("S3_BUCKET_NAME", "policy-documents")
        self.client = None
        self.connect()

    def connect(self):
        """Establish S3 connection."""
        try:
            self.client = boto3.client(
                "s3",
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                region_name=self.region,
            )
            print(f"✅ S3 connected: {self.bucket}@{self.region}")
            return self.client
        except ClientError as e:
            print(f"❌ S3 connection error: {str(e)}")
            raise
        except Exception as e:
            print(f"❌ S3 initialization error: {str(e)}")
            raise

    def disconnect(self):
        """Close S3 connection (no-op for boto3 but kept for symmetry)."""
        if self.client:
            print("✅ S3 disconnected")

    def get_client(self):
        """Get S3 client."""
        if not self.client:
            self.connect()
        return self.client

    def check_bucket_exists(self) -> bool:
        """Check if S3 bucket exists."""
        try:
            self.client.head_bucket(Bucket=self.bucket)
            print(f"✅ Bucket exists: {self.bucket}")
            return True
        except ClientError as e:
            print(f"❌ Bucket check error: {str(e)}")
            return False

    def list_objects(self, prefix: str = None, max_keys: int = 1000) -> List[Dict]:
        """
        List objects in bucket with optional prefix.

        Args:
            prefix: Prefix to filter objects (e.g., "policies/POL-123/")
            max_keys: Maximum number of keys to return

        Returns:
            List of object metadata dictionaries
        """
        try:
            response = self.client.list_objects_v2(
                Bucket=self.bucket, Prefix=prefix or "", MaxKeys=max_keys
            )

            objects = []
            if "Contents" in response:
                for obj in response["Contents"]:
                    # Skip the prefix itself
                    if prefix and obj["Key"] == prefix:
                        continue
                    objects.append(
                        {
                            "key": obj["Key"],
                            "size": obj["Size"],
                            "last_modified": obj["LastModified"].isoformat(),
                            "storage_class": obj.get("StorageClass", "STANDARD"),
                            "etag": obj.get("ETag"),
                        }
                    )

            print(f"✅ Listed {len(objects)} objects with prefix: {prefix}")
            return objects
        except ClientError as e:
            print(f"❌ List objects error: {str(e)}")
            return []

    def get_object_metadata(self, key: str) -> Dict:
        """
        Get metadata for a single object.

        Args:
            key: S3 object key

        Returns:
            Object metadata dictionary
        """
        try:
            response = self.client.head_object(Bucket=self.bucket, Key=key)

            metadata = {
                "key": key,
                "size": response["ContentLength"],
                "last_modified": response["LastModified"].isoformat(),
                "content_type": response.get("ContentType", "unknown"),
                "etag": response.get("ETag"),
                "storage_class": response.get("StorageClass", "STANDARD"),
                "version_id": response.get("VersionId"),
                "metadata": response.get("Metadata", {}),
            }

            return metadata
        except ClientError as e:
            print(f"❌ Get metadata error: {str(e)}")
            return {}

    def generate_presigned_url(
        self, key: str, expires_in: int = 3600, method: str = "get_object"
    ) -> str:
        """
        Generate presigned URL for S3 object.

        Args:
            key: S3 object key
            expires_in: URL expiration time in seconds (default: 1 hour)
            method: S3 operation (get_object, put_object, delete_object)

        Returns:
            Presigned URL string
        """
        allowed_methods = {"get_object", "put_object", "delete_object"}
        if method not in allowed_methods:
            raise ValueError(f"Unsupported method {method}. Allowed: {allowed_methods}")

        try:
            url = self.client.generate_presigned_url(
                ClientMethod=method,
                Params={"Bucket": self.bucket, "Key": key},
                ExpiresIn=expires_in,
            )
            print(f"✅ Generated presigned URL for: {key} (method={method})")
            return url
        except ClientError as e:
            print(f"❌ Generate URL error: {str(e)}")
            return ""

    def upload_file(self, local_path: str, s3_key: str) -> bool:
        """
        Upload file to S3.

        Args:
            local_path: Local file path
            s3_key: S3 object key

        Returns:
            True if successful, False otherwise
        """
        try:
            self.client.upload_file(local_path, self.bucket, s3_key)
            print(f"✅ Uploaded: {local_path} → s3://{self.bucket}/{s3_key}")
            return True
        except ClientError as e:
            print(f"❌ Upload error: {str(e)}")
            return False
        except FileNotFoundError:
            print(f"❌ File not found: {local_path}")
            return False

    def download_file(self, s3_key: str, local_path: str) -> bool:
        """
        Download file from S3.

        Args:
            s3_key: S3 object key
            local_path: Local destination path

        Returns:
            True if successful, False otherwise
        """
        try:
            self.client.download_file(self.bucket, s3_key, local_path)
            print(f"✅ Downloaded: s3://{self.bucket}/{s3_key} → {local_path}")
            return True
        except ClientError as e:
            print(f"❌ Download error: {str(e)}")
            return False

    def delete_object(self, key: str) -> bool:
        """
        Delete object from S3.

        Args:
            key: S3 object key

        Returns:
            True if successful, False otherwise
        """
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
            print(f"✅ Deleted: {key}")
            return True
        except ClientError as e:
            print(f"❌ Delete error: {str(e)}")
            return False

    def copy_object(self, source_key: str, dest_key: str) -> bool:
        """
        Copy object within bucket.

        Args:
            source_key: Source S3 object key
            dest_key: Destination S3 object key

        Returns:
            True if successful, False otherwise
        """
        try:
            copy_source = {"Bucket": self.bucket, "Key": source_key}
            self.client.copy_object(Bucket=self.bucket, CopySource=copy_source, Key=dest_key)
            print(f"✅ Copied: {source_key} → {dest_key}")
            return True
        except ClientError as e:
            print(f"❌ Copy error: {str(e)}")
            return False


class S3Queries:
    """Pre-built queries for S3 document retrieval."""

    @staticmethod
    def serialize_metadata(metadata: Dict) -> Dict:
        """Serialize S3 metadata for JSON output."""
        serialized = {}
        for key, value in metadata.items():
            if isinstance(value, datetime):
                serialized[key] = value.isoformat()
            else:
                serialized[key] = value
        return serialized

    # ========== POLICY DOCUMENT QUERIES ==========

    @staticmethod
    def list_policy_documents(s3: S3Connection, policy_number: str) -> Dict:
        """
        List all documents for a policy.

        Args:
            s3: S3Connection instance
            policy_number: Policy ID (e.g., "POL-AUTO-10001")

        Returns:
            dict with document metadata and counts
        """
        prefix = f"policies/{policy_number}/"
        documents = s3.list_objects(prefix=prefix)

        result = {
            "policy_number": policy_number,
            "prefix": prefix,
            "total_documents": len(documents),
            "documents": [],
        }

        for doc in documents:
            key = doc["key"]
            filename = key.replace(prefix, "")

            result["documents"].append(
                {
                    "filename": filename,
                    "key": key,
                    "size_bytes": doc["size"],
                    "size_mb": round(doc["size"] / (1024 * 1024), 2),
                    "last_modified": doc["last_modified"],
                    "storage_class": doc["storage_class"],
                }
            )

        return result

    @staticmethod
    def get_policy_document_url(
        s3: S3Connection, policy_number: str, document_name: str, expires_in: int = 3600
    ) -> Dict:
        """
        Get presigned URL for policy document.

        Args:
            s3: S3Connection instance
            policy_number: Policy ID
            document_name: Document filename
            expires_in: URL expiration in seconds

        Returns:
            Dictionary with URL and metadata
        """
        key = f"policies/{policy_number}/{document_name}"

        try:
            url = s3.generate_presigned_url(key, expires_in=expires_in, method="get_object")
            metadata = s3.get_object_metadata(key)

            return {
                "policy_number": policy_number,
                "document_name": document_name,
                "key": key,
                "url": url,
                "expires_in_seconds": expires_in,
                "expires_at": (datetime.utcnow() + timedelta(seconds=expires_in)).isoformat(),
                "metadata": S3Queries.serialize_metadata(metadata),
            }
        except Exception as e:
            print(f"❌ Error generating URL: {str(e)}")
            return {"error": str(e)}

    @staticmethod
    def get_policy_document_metadata(s3: S3Connection, policy_number: str, document_name: str) -> Dict:
        """
        Get metadata for policy document.
        """
        key = f"policies/{policy_number}/{document_name}"
        metadata = s3.get_object_metadata(key)

        if metadata:
            return {
                "policy_number": policy_number,
                "document_name": document_name,
                "key": key,
                "metadata": S3Queries.serialize_metadata(metadata),
            }
        else:
            return {"error": f"Document not found: {key}"}

    @staticmethod
    def download_policy_document(
        s3: S3Connection, policy_number: str, document_name: str, local_path: str
    ) -> Dict:
        """
        Download policy document to local file.
        """
        key = f"policies/{policy_number}/{document_name}"
        success = s3.download_file(key, local_path)

        return {
            "policy_number": policy_number,
            "document_name": document_name,
            "key": key,
            "local_path": local_path,
            "success": success,
            "timestamp": datetime.utcnow().isoformat(),
        }

    @staticmethod
    def upload_policy_document(s3: S3Connection, policy_number: str, local_path: str, document_name: Optional[str] = None) -> Dict:
        """
        Upload local file to policy folder in S3.

        If document_name is not provided, local filename will be used.
        """
        if not document_name:
            document_name = os.path.basename(local_path)
        key = f"policies/{policy_number}/{document_name}"
        success = s3.upload_file(local_path, key)
        return {"policy_number": policy_number, "document_name": document_name, "key": key, "success": success}

    @staticmethod
    def delete_policy_document(s3: S3Connection, policy_number: str, document_name: str) -> Dict:
        """
        Delete a policy document.
        """
        key = f"policies/{policy_number}/{document_name}"
        success = s3.delete_object(key)
        return {"policy_number": policy_number, "document_name": document_name, "key": key, "deleted": success}

    @staticmethod
    def copy_policy_document(s3: S3Connection, src_policy_number: str, src_document_name: str, dest_policy_number: str, dest_document_name: Optional[str] = None) -> Dict:
        """
        Copy a document from one policy folder to another.
        """
        if not dest_document_name:
            dest_document_name = src_document_name
        source_key = f"policies/{src_policy_number}/{src_document_name}"
        dest_key = f"policies/{dest_policy_number}/{dest_document_name}"
        success = s3.copy_object(source_key, dest_key)
        return {"src_key": source_key, "dest_key": dest_key, "copied": success}

    # ========== CLAIM DOCUMENT QUERIES ==========

    @staticmethod
    def list_claim_documents(s3: S3Connection, claim_number: str) -> Dict:
        """
        List all documents for a claim.
        """
        prefix = f"claims/{claim_number}/"
        documents = s3.list_objects(prefix=prefix)

        result = {
            "claim_number": claim_number,
            "prefix": prefix,
            "total_documents": len(documents),
            "documents": [],
        }

        for doc in documents:
            key = doc["key"]
            filename = key.replace(prefix, "")

            result["documents"].append(
                {
                    "filename": filename,
                    "key": key,
                    "size_bytes": doc["size"],
                    "size_mb": round(doc["size"] / (1024 * 1024), 2),
                    "last_modified": doc["last_modified"],
                    "storage_class": doc["storage_class"],
                }
            )

        return result

    @staticmethod
    def get_claim_document_url(
        s3: S3Connection, claim_number: str, document_name: str, expires_in: int = 3600
    ) -> Dict:
        """
        Get presigned URL for claim document.
        """
        key = f"claims/{claim_number}/{document_name}"

        try:
            url = s3.generate_presigned_url(key, expires_in=expires_in, method="get_object")
            metadata = s3.get_object_metadata(key)

            return {
                "claim_number": claim_number,
                "document_name": document_name,
                "key": key,
                "url": url,
                "expires_in_seconds": expires_in,
                "expires_at": (datetime.utcnow() + timedelta(seconds=expires_in)).isoformat(),
                "metadata": S3Queries.serialize_metadata(metadata),
            }
        except Exception as e:
            print(f"❌ Error generating URL: {str(e)}")
            return {"error": str(e)}

    @staticmethod
    def get_claim_document_metadata(s3: S3Connection, claim_number: str, document_name: str) -> Dict:
        """
        Get metadata for claim document.
        """
        key = f"claims/{claim_number}/{document_name}"
        metadata = s3.get_object_metadata(key)

        if metadata:
            return {
                "claim_number": claim_number,
                "document_name": document_name,
                "key": key,
                "metadata": S3Queries.serialize_metadata(metadata),
            }
        else:
            return {"error": f"Document not found: {key}"}

    @staticmethod
    def download_claim_document(s3: S3Connection, claim_number: str, document_name: str, local_path: str) -> Dict:
        """
        Download claim document to local file.
        """
        key = f"claims/{claim_number}/{document_name}"
        success = s3.download_file(key, local_path)

        return {
            "claim_number": claim_number,
            "document_name": document_name,
            "key": key,
            "local_path": local_path,
            "success": success,
            "timestamp": datetime.utcnow().isoformat(),
        }

    @staticmethod
    def upload_claim_document(s3: S3Connection, claim_number: str, local_path: str, document_name: Optional[str] = None) -> Dict:
        """
        Upload local file to claim folder in S3.
        """
        if not document_name:
            document_name = os.path.basename(local_path)
        key = f"claims/{claim_number}/{document_name}"
        success = s3.upload_file(local_path, key)
        return {"claim_number": claim_number, "document_name": document_name, "key": key, "success": success}

    @staticmethod
    def delete_claim_document(s3: S3Connection, claim_number: str, document_name: str) -> Dict:
        """
        Delete a claim document.
        """
        key = f"claims/{claim_number}/{document_name}"
        success = s3.delete_object(key)
        return {"claim_number": claim_number, "document_name": document_name, "key": key, "deleted": success}

    @staticmethod
    def copy_claim_document(s3: S3Connection, src_claim_number: str, src_document_name: str, dest_claim_number: str, dest_document_name: Optional[str] = None) -> Dict:
        """
        Copy a document from one claim folder to another.
        """
        if not dest_document_name:
            dest_document_name = src_document_name
        source_key = f"claims/{src_claim_number}/{src_document_name}"
        dest_key = f"claims/{dest_claim_number}/{dest_document_name}"
        success = s3.copy_object(source_key, dest_key)
        return {"src_key": source_key, "dest_key": dest_key, "copied": success}

    # ========== SEARCH / UTIL HELPERS ==========

    @staticmethod
    def search_documents(s3: S3Connection, query_prefix: str, max_keys: int = 1000) -> Dict:
        """
        Search/list objects under a prefix. Useful for ad-hoc lookups.
        """
        docs = s3.list_objects(prefix=query_prefix, max_keys=max_keys)
        return {"prefix": query_prefix, "total_found": len(docs), "documents": docs}

    @staticmethod
    def generate_upload_url_for_policy(s3: S3Connection, policy_number: str, document_name: str, expires_in: int = 3600) -> Dict:
        """
        Generate a presigned PUT URL so clients can upload directly to S3.
        """
        key = f"policies/{policy_number}/{document_name}"
        try:
            url = s3.generate_presigned_url(key, expires_in=expires_in, method="put_object")
            return {
                "policy_number": policy_number,
                "document_name": document_name,
                "key": key,
                "upload_url": url,
                "expires_in_seconds": expires_in,
                "expires_at": (datetime.utcnow() + timedelta(seconds=expires_in)).isoformat(),
            }
        except Exception as e:
            print(f"❌ Error generating upload URL: {str(e)}")
            return {"error": str(e)}

    @staticmethod
    def generate_upload_url_for_claim(s3: S3Connection, claim_number: str, document_name: str, expires_in: int = 3600) -> Dict:
        """
        Generate a presigned PUT URL so clients can upload directly to S3 for claim docs.
        """
        key = f"claims/{claim_number}/{document_name}"
        try:
            url = s3.generate_presigned_url(key, expires_in=expires_in, method="put_object")
            return {
                "claim_number": claim_number,
                "document_name": document_name,
                "key": key,
                "upload_url": url,
                "expires_in_seconds": expires_in,
                "expires_at": (datetime.utcnow() + timedelta(seconds=expires_in)).isoformat(),
            }
        except Exception as e:
            print(f"❌ Error generating upload URL: {str(e)}")
            return {"error": str(e)}
