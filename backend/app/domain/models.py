from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


supplier_product = Table(
    "supplier_product",
    Base.metadata,
    Column("supplier_id", ForeignKey("suppliers.id"), primary_key=True),
    Column("product_id", ForeignKey("product_services.id"), primary_key=True),
)


project_supplier = Table(
    "project_supplier",
    Base.metadata,
    Column("project_id", ForeignKey("procurement_projects.id"), primary_key=True),
    Column("supplier_id", ForeignKey("suppliers.id"), primary_key=True),
)


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    canonical_name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name_en: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    country: Mapped[str] = mapped_column(String(64), default="中国")
    registered_date: Mapped[date | None] = mapped_column(Date)
    credit_rating: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    products: Mapped[list[ProductService]] = relationship(
        secondary=supplier_product,
        back_populates="suppliers",
    )
    projects: Mapped[list[ProcurementProject]] = relationship(
        secondary=project_supplier,
        back_populates="suppliers",
    )
    evaluations: Mapped[list[Evaluation]] = relationship(back_populates="supplier")
    contracts: Mapped[list[Contract]] = relationship(back_populates="supplier")
    documents: Mapped[list[Document]] = relationship(back_populates="supplier")


class ProductService(Base):
    __tablename__ = "product_services"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    canonical_name: Mapped[str] = mapped_column(String(200), unique=True)
    name_en: Mapped[str | None] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(100), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")

    suppliers: Mapped[list[Supplier]] = relationship(
        secondary=supplier_product,
        back_populates="products",
    )
    evaluations: Mapped[list[Evaluation]] = relationship(back_populates="product")
    documents: Mapped[list[Document]] = relationship(back_populates="product")


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)

    projects: Mapped[list[ProcurementProject]] = relationship(back_populates="department")
    contracts: Mapped[list[Contract]] = relationship(back_populates="department")
    evaluations: Mapped[list[Evaluation]] = relationship(back_populates="department")


class ProcurementProject(Base):
    __tablename__ = "procurement_projects"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), index=True)
    budget_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")

    department: Mapped[Department] = relationship(back_populates="projects")
    suppliers: Mapped[list[Supplier]] = relationship(
        secondary=project_supplier,
        back_populates="projects",
    )
    contracts: Mapped[list[Contract]] = relationship(back_populates="project")


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(64))
    version: Mapped[str] = mapped_column(String(64))
    priority: Mapped[int] = mapped_column(Integer, default=50)
    uri: Mapped[str | None] = mapped_column(String(500))
    checksum: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    contracts: Mapped[list[Contract]] = relationship(back_populates="data_source")
    evaluations: Mapped[list[Evaluation]] = relationship(back_populates="data_source")
    documents: Mapped[list[Document]] = relationship(back_populates="data_source")


class Contract(Base):
    __tablename__ = "contracts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    contract_number: Mapped[str] = mapped_column(String(64), unique=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("procurement_projects.id"), index=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"), index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), index=True)
    data_source_id: Mapped[str] = mapped_column(ForeignKey("data_sources.id"))
    signed_date: Mapped[date] = mapped_column(Date, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(8), default="CNY")
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    version: Mapped[str] = mapped_column(String(32), default="1.0")

    project: Mapped[ProcurementProject] = relationship(back_populates="contracts")
    supplier: Mapped[Supplier] = relationship(back_populates="contracts")
    department: Mapped[Department] = relationship(back_populates="contracts")
    data_source: Mapped[DataSource] = relationship(back_populates="contracts")
    payments: Mapped[list[Payment]] = relationship(
        back_populates="contract",
        cascade="all, delete-orphan",
    )


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    contract_id: Mapped[str] = mapped_column(ForeignKey("contracts.id"), index=True)
    payment_reference: Mapped[str] = mapped_column(String(64), unique=True)
    payment_date: Mapped[date] = mapped_column(Date, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    status: Mapped[str] = mapped_column(String(32), default="PAID")

    contract: Mapped[Contract] = relationship(back_populates="payments")


class Evaluation(Base):
    __tablename__ = "evaluations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"), index=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("product_services.id"), index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), index=True)
    data_source_id: Mapped[str] = mapped_column(ForeignKey("data_sources.id"))
    evaluation_date: Mapped[date] = mapped_column(Date, index=True)
    overall_score: Mapped[float] = mapped_column(Float)
    technical_score: Mapped[float] = mapped_column(Float)
    delivery_score: Mapped[float] = mapped_column(Float)
    service_score: Mapped[float] = mapped_column(Float)
    source_version: Mapped[str] = mapped_column(String(32), default="1.0")

    supplier: Mapped[Supplier] = relationship(back_populates="evaluations")
    product: Mapped[ProductService | None] = relationship(back_populates="evaluations")
    department: Mapped[Department] = relationship(back_populates="evaluations")
    data_source: Mapped[DataSource] = relationship(back_populates="evaluations")


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("checksum", "version", name="uq_document_content_version"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    data_source_id: Mapped[str] = mapped_column(ForeignKey("data_sources.id"), index=True)
    supplier_id: Mapped[str | None] = mapped_column(ForeignKey("suppliers.id"), index=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("product_services.id"), index=True)
    ingestion_id: Mapped[str] = mapped_column(String(64), index=True)
    file_name: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(16))
    document_type: Mapped[str] = mapped_column(String(64))
    version: Mapped[str] = mapped_column(String(32))
    data_time: Mapped[datetime | None] = mapped_column(DateTime)
    checksum: Mapped[str] = mapped_column(String(64), index=True)
    parse_quality: Mapped[str] = mapped_column(String(32), default="HIGH")
    source_uri: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    data_source: Mapped[DataSource] = relationship(back_populates="documents")
    supplier: Mapped[Supplier | None] = relationship(back_populates="documents")
    product: Mapped[ProductService | None] = relationship(back_populates="documents")
    chunks: Mapped[list[DocumentChunk]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    chunk_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    text: Mapped[str] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(String(255))
    section_path: Mapped[list[str]] = mapped_column(JSON, default=list)
    table_content: Mapped[list[list[str]]] = mapped_column(JSON, default=list)
    page_number: Mapped[int | None] = mapped_column(Integer)
    sheet_name: Mapped[str | None] = mapped_column(String(128))
    source_location: Mapped[str] = mapped_column(String(255))
    supplier_id: Mapped[str | None] = mapped_column(String(64), index=True)
    product_id: Mapped[str | None] = mapped_column(String(64), index=True)
    access_tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    checksum: Mapped[str] = mapped_column(String(64))
    parse_quality: Mapped[str] = mapped_column(String(32), default="HIGH")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    document: Mapped[Document] = relationship(back_populates="chunks")


class MetricDefinition(Base):
    __tablename__ = "metric_definitions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(100))
    business_definition: Mapped[str] = mapped_column(Text)
    formula: Mapped[str] = mapped_column(String(255))
    field_name: Mapped[str] = mapped_column(String(100))
    allowed_aggregations: Mapped[list[str]] = mapped_column(JSON)
    supported_dimensions: Mapped[list[str]] = mapped_column(JSON)
    time_field: Mapped[str | None] = mapped_column(String(100))
    data_source: Mapped[str] = mapped_column(String(100))
    caliber_note: Mapped[str] = mapped_column(Text)


class EntityAlias(Base):
    __tablename__ = "entity_aliases"
    __table_args__ = (UniqueConstraint("entity_type", "normalized_alias", name="uq_entity_alias"),)

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(32), index=True)
    alias: Mapped[str] = mapped_column(String(255), index=True)
    normalized_alias: Mapped[str] = mapped_column(String(255), index=True)
    canonical_entity_id: Mapped[str] = mapped_column(String(64), index=True)
    source: Mapped[str] = mapped_column(String(100), default="seed")
    priority: Mapped[int] = mapped_column(Integer, default=100)


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    total_files: Mapped[int] = mapped_column(Integer, default=0)
    succeeded_files: Mapped[int] = mapped_column(Integer, default=0)
    failed_files: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)

    files: Mapped[list[IngestionFile]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )


class IngestionFile(Base):
    __tablename__ = "ingestion_files"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("ingestion_jobs.id"), index=True)
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"))
    file_name: Mapped[str] = mapped_column(String(255))
    checksum: Mapped[str | None] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)
    preview: Mapped[str | None] = mapped_column(Text)

    job: Mapped[IngestionJob] = relationship(back_populates="files")
    document: Mapped[Document | None] = relationship()


class NormalizedValue(Base):
    __tablename__ = "normalized_values"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(32), index=True)
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    field_name: Mapped[str] = mapped_column(String(100), index=True)
    raw_value: Mapped[str] = mapped_column(Text)
    standard_value: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(String(64))
    source_priority: Mapped[int] = mapped_column(Integer)
    source_updated_at: Mapped[datetime] = mapped_column(DateTime)
    conflict_status: Mapped[bool] = mapped_column(Boolean, default=False)


class ConflictRecord(Base):
    __tablename__ = "conflict_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(32), index=True)
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    field_name: Mapped[str] = mapped_column(String(100))
    candidates: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    adopted_value: Mapped[str] = mapped_column(Text)
    adopted_reason: Mapped[str] = mapped_column(String(255))
    resolved_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
