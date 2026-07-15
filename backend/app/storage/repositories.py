from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.domain.models import Document, EntityAlias, Supplier


def normalize_lookup(value: str) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", value.casefold())


class SupplierRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list(self) -> list[Supplier]:
        return list(self.session.scalars(select(Supplier).order_by(Supplier.canonical_name)))

    def get(self, supplier_id: str) -> Supplier | None:
        return self.session.get(Supplier, supplier_id)

    def resolve(self, name_or_alias: str) -> Supplier | None:
        normalized = normalize_lookup(name_or_alias)
        supplier = self.session.scalar(
            select(Supplier).where(
                (Supplier.canonical_name == name_or_alias) | (Supplier.name_en == name_or_alias)
            )
        )
        if supplier is not None:
            return supplier
        alias = self.session.scalar(
            select(EntityAlias).where(
                EntityAlias.entity_type == "supplier",
                EntityAlias.normalized_alias == normalized,
            )
        )
        return self.session.get(Supplier, alias.canonical_entity_id) if alias else None


class DocumentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list(self, supplier_id: str | None = None) -> list[Document]:
        statement = select(Document).options(selectinload(Document.chunks))
        if supplier_id:
            statement = statement.where(Document.supplier_id == supplier_id)
        return list(self.session.scalars(statement.order_by(Document.file_name)))

    def by_checksum_version(self, checksum: str, version: str) -> Document | None:
        return self.session.scalar(
            select(Document).where(Document.checksum == checksum, Document.version == version)
        )
