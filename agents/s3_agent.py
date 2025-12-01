# agents/s3_agent.py
import json
import os
import boto3
from langchain.tools import tool
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI

# ---------- S3 Tools ----------

@tool
def list_policy_documents(policy_number: str) -> str:
    """List all scanned documents (PDFs, images) for a policy in S3.
    Args:
        policy_number: The policy number
    """
    try:
        s3_client = boto3.client(
            's3',
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name=os.getenv("AWS_REGION", "us-east-1")
        )
        
        bucket = os.getenv("S3_BUCKET_NAME", "policy-documents")
        prefix = f"policies/{policy_number}/"
        
        response = s3_client.list_objects_v2(Bucket=bucket, Prefix=prefix)
        
        if 'Contents' not in response:
            return json.dumps({"files": [], "message": f"No documents found for policy {policy_number}"})
        
        files = [
            {
                "key": obj['Key'],
                "size_bytes": obj['Size'],
                "last_modified": obj['LastModified'].isoformat()
            }
            for obj in response['Contents']
            if obj['Key'] != prefix  # Exclude the prefix itself
        ]
        
        return json.dumps({"policy_number": policy_number, "files": files})
    except Exception as e:
        return json.dumps({"error": f"S3 error: {str(e)}"})


@tool
def get_document_url(policy_number: str, document_name: str) -> str:
    """Generate a presigned URL to download a document from S3.
    Args:
        policy_number: The policy number
        document_name: The document filename
    """
    try:
        s3_client = boto3.client(
            's3',
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name=os.getenv("AWS_REGION", "us-east-1")
        )
        
        bucket = os.getenv("S3_BUCKET_NAME", "policy-documents")
        key = f"policies/{policy_number}/{document_name}"
        
        url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': bucket, 'Key': key},
            ExpiresIn=3600  # URL expires in 1 hour
        )
        
        return json.dumps({"url": url, "expires_in_seconds": 3600})
    except Exception as e:
        return json.dumps({"error": f"S3 error: {str(e)}"})


@tool
def get_document_metadata(policy_number: str, document_name: str) -> str:
    """Get metadata (file type, size, upload date) for a policy document.
    Args:
        policy_number: The policy number
        document_name: The document filename
    """
    try:
        s3_client = boto3.client(
            's3',
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name=os.getenv("AWS_REGION", "us-east-1")
        )
        
        bucket = os.getenv("S3_BUCKET_NAME", "policy-documents")
        key = f"policies/{policy_number}/{document_name}"
        
        response = s3_client.head_object(Bucket=bucket, Key=key)
        
        metadata = {
            "filename": document_name,
            "size_bytes": response['ContentLength'],
            "content_type": response.get('ContentType', 'unknown'),
            "last_modified": response['LastModified'].isoformat(),
            "etag": response.get('ETag')
        }
        
        return json.dumps(metadata)
    except Exception as e:
        return json.dumps({"error": f"S3 error: {str(e)}"})


def create_s3_agent():
    """Create the S3 document agent."""
    model = ChatOpenAI(model="gpt-4o")
    agent = create_agent(
        model=model,
        tools=[
            list_policy_documents,
            get_document_url,
            get_document_metadata,
        ],
        system_prompt="""You are an S3 document retrieval agent. Your job is to find and list scanned 
        policy documents (PDFs, images, forms) stored in AWS S3 for insurance policies.
        Return raw file information and metadata - do not summarize or interpret the documents.
        Return data as JSON."""
    )
    return agent