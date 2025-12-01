# app/db/models.py
from __future__ import annotations
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Column,
    String,
    DateTime,
    Integer,
    Numeric,
    ForeignKey,
    Date,
    Boolean,
    Enum,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class Customer(Base):
    __tablename__ = "customers"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), nullable=False, unique=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    phone = Column(String(50))
    address = Column(String(255))
    city = Column(String(100))
    state = Column(String(50))
    zip_code = Column(String(20))
    date_of_birth = Column(Date)

    policies = relationship("Policy", back_populates="customer")


class Policy(Base):
    __tablename__ = "policies"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    policy_number = Column(String(50), nullable=False, unique=True)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)
    policy_type = Column(String(50))
    status = Column(String(50))
    premium_amount = Column(Numeric(12, 2))
    coverage_amount = Column(Numeric(14, 2))
    deductible = Column(Numeric(12, 2))
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    description = Column(Text)

    customer = relationship("Customer", back_populates="policies")
    claims = relationship("Claim", back_populates="policy")
    documents = relationship("Document", back_populates="policy")


class Claim(Base):
    __tablename__ = "claims"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    claim_number = Column(String(50), nullable=False, unique=True)
    policy_id = Column(UUID(as_uuid=True), ForeignKey("policies.id"), nullable=False)
    status = Column(String(50))
    claim_type = Column(String(50))
    claim_amount = Column(Numeric(12, 2))
    approved_amount = Column(Numeric(12, 2), nullable=True)
    incident_date = Column(DateTime)
    filed_date = Column(DateTime)
    description = Column(Text)
    resolution_notes = Column(Text, nullable=True)

    policy = relationship("Policy", back_populates="claims")
    documents = relationship("Document", back_populates="claim")


class Document(Base):
    __tablename__ = "documents"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_name = Column(String(255))
    document_type = Column(String(50))
    storage_path = Column(String(512))
    storage_provider = Column(String(50))
    file_size_bytes = Column(Integer)
    mime_type = Column(String(120))
    policy_id = Column(UUID(as_uuid=True), ForeignKey("policies.id"), nullable=True)
    claim_id = Column(UUID(as_uuid=True), ForeignKey("claims.id"), nullable=True)
    uploaded_by = Column(String(255))
    is_archived = Column(Boolean, default=False)

    policy = relationship("Policy", back_populates="documents")
    claim = relationship("Claim", back_populates="documents")
