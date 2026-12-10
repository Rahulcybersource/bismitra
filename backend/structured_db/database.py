"""
BIS Mitra - Database Layer
SQLAlchemy async models and session management
"""
from contextlib import asynccontextmanager
from datetime import date
from typing import AsyncGenerator, List, Optional
from uuid import UUID, uuid4

from enum import Enum as PyEnum
from sqlalchemy import (
    ARRAY,
    DATE,
    DECIMAL,
    TEXT,
    Boolean,
    Column,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID, ARRAY as PG_ARRAY
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from backend.config import settings


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


# ===========================================
# Enums
# ===========================================
class SchemeType(str, PyEnum):
    SCHEME_I = "SCHEME_I"
    SCHEME_II = "SCHEME_II"
    FMCS = "FMCS"
    ECO_MARK = "ECO_MARK"
    HALLMARKING = "HALLMARKING"


class NablStatus(str, PyEnum):
    ACCREDITED = "ACCREDITED"
    NOT_ACCREDITED = "NOT_ACCREDITED"
    EXPIRED = "EXPIRED"


# ===========================================
# Models
# ===========================================
class TestingLab(Base):
    """BIS Recognized Testing Laboratory"""

    __tablename__ = "testing_labs"

    lab_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    lab_name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    pincode: Mapped[str] = mapped_column(String(10), nullable=False)
    contact_person: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    is_codes_covered: Mapped[List[str]] = mapped_column(PG_ARRAY(Text), nullable=False)
    nabl_accredited: Mapped[bool] = mapped_column(Boolean, default=True)
    nabl_cert_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    nabl_validity: Mapped[Optional[date]] = mapped_column(DATE, nullable=True)
    nabl_status: Mapped[NablStatus] = mapped_column(
        SQLEnum(NablStatus, name="nabl_status"), default=NablStatus.ACCREDITED
    )
    bis_recognized: Mapped[bool] = mapped_column(Boolean, default=True)
    bis_recognition_date: Mapped[Optional[date]] = mapped_column(DATE, nullable=True)
    scope_of_recognition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(nullable=True)
    created_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("ix_testing_labs_city_state", "city", "state"),
        Index("ix_testing_labs_is_codes", "is_codes_covered", postgresql_using="gin"),
        Index("ix_testing_labs_nabl", "nabl_accredited", "nabl_status"),
        Index("ix_testing_labs_bis", "bis_recognized"),
    )


class QcoProduct(Base):
    """Quality Control Order - Mandatory Product"""

    __tablename__ = "qco_products"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    hsn_code: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    product_category: Mapped[str] = mapped_column(String(255), nullable=False)
    product_description: Mapped[str] = mapped_column(Text, nullable=False)
    applicable_is_codes: Mapped[List[str]] = mapped_column(PG_ARRAY(Text), nullable=False)
    scheme: Mapped[SchemeType] = mapped_column(SQLEnum(SchemeType, name="scheme_type"), nullable=False)
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True)
    gazette_notification: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    effective_date: Mapped[Optional[date]] = mapped_column(DATE, nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("ix_qco_products_scheme", "scheme"),
        Index("ix_qco_products_is_codes", "applicable_is_codes", postgresql_using="gin"),
        Index("ix_qco_products_mandatory", "mandatory"),
    )


class CertificationFee(Base):
    """Certification Fee Structure"""

    __tablename__ = "certification_fees"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    scheme: Mapped[SchemeType] = mapped_column(SQLEnum(SchemeType, name="scheme_type"), nullable=False, index=True)
    fee_category: Mapped[str] = mapped_column(String(100), nullable=False)
    fee_name: Mapped[str] = mapped_column(String(255), nullable=False)
    fee_amount: Mapped[Optional[float]] = mapped_column(DECIMAL(12, 2), nullable=True)
    fee_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    fee_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    effective_from: Mapped[date] = mapped_column(DATE, server_default=func.current_date())
    effective_to: Mapped[Optional[date]] = mapped_column(DATE, nullable=True)
    created_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LabTestingEstimate(Base):
    """Lab Testing Cost & Duration Estimates"""

    __tablename__ = "lab_testing_estimates"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    is_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    standard_title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    estimated_cost_min: Mapped[Optional[float]] = mapped_column(DECIMAL(12, 2), nullable=True)
    estimated_cost_max: Mapped[Optional[float]] = mapped_column(DECIMAL(12, 2), nullable=True)
    duration_days_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_days_max: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    key_tests: Mapped[List[str]] = mapped_column(PG_ARRAY(Text), nullable=True)
    created_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class HallmarkingInfo(Base):
    """Hallmarking Purity Grades"""

    __tablename__ = "hallmarking_info"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    grade: Mapped[str] = mapped_column(String(20), nullable=False)
    fineness: Mapped[str] = mapped_column(String(10), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ComplaintType(Base):
    """Consumer Complaint Types"""

    __tablename__ = "complaint_types"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    type_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    type_name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_required: Mapped[List[str]] = mapped_column(PG_ARRAY(Text), nullable=True)
    process_steps: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[date] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# ===========================================
# Database Engine & Session
# ===========================================
def get_database_url() -> str:
    """Get database URL with async driver."""
    url = settings.database_url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://")
    elif url.startswith("sqlite://"):
        return url.replace("sqlite://", "sqlite+aiosqlite://")
    return url


engine = create_async_engine(
    get_database_url(),
    echo=settings.is_development,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

async_session_maker = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def init_db() -> None:
    """Initialize database - create all tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """Close database connections."""
    await engine.dispose()


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Get database session."""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ===========================================
# Repository Functions
# ===========================================
class LabRepository:
    """Repository for testing lab queries."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_by_is_code(
        self,
        is_code: str,
        city: Optional[str] = None,
        state: Optional[str] = None,
        nabl_only: bool = True,
        limit: int = 20,
    ) -> List[TestingLab]:
        """Find labs covering a specific IS code (exact match)."""
        # Use PostgreSQL array @> operator (contains)
        stmt = select(TestingLab).where(
            TestingLab.is_codes_covered.op("@>")([is_code]),
            TestingLab.bis_recognized == True,
        )

        if nabl_only:
            stmt = stmt.where(
                TestingLab.nabl_accredited == True,
                TestingLab.nabl_status == NablStatus.ACCREDITED,
            )

        if city:
            from sqlalchemy import func
            if city.strip().lower() in ("delhi ncr", "ncr"):
                stmt = stmt.where(
                    func.lower(TestingLab.city).in_(
                        ["delhi", "new delhi", "gurugram", "gurgaon", "noida", "faridabad", "ghaziabad"]
                    )
                )
            else:
                stmt = stmt.where(TestingLab.city.ilike(f"%{city}%"))

        if state:
            stmt = stmt.where(TestingLab.state.ilike(f"%{state}%"))

        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_by_is_code_partial(
        self,
        is_code: str,
        city: Optional[str] = None,
        state: Optional[str] = None,
        nabl_only: bool = True,
        limit: int = 20,
    ) -> List[TestingLab]:
        """Find labs covering an IS code (partial match - matches IS 13252 against IS 13252 (Part 1))."""
        from sqlalchemy import func
        # Use array_to_string to convert array to comma-separated string, then use ILIKE for partial match
        stmt = select(TestingLab).where(
            func.array_to_string(TestingLab.is_codes_covered, ',').ilike(f"%{is_code}%"),
            TestingLab.bis_recognized == True,
        )

        if nabl_only:
            stmt = stmt.where(
                TestingLab.nabl_accredited == True,
                TestingLab.nabl_status == NablStatus.ACCREDITED,
            )

        if city:
            stmt = stmt.where(TestingLab.city.ilike(f"%{city}%"))

        if state:
            stmt = stmt.where(TestingLab.state.ilike(f"%{state}%"))

        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_by_location(
        self,
        city: Optional[str] = None,
        state: Optional[str] = None,
        is_codes: Optional[List[str]] = None,
        limit: int = 50,
    ) -> List[TestingLab]:
        """Find labs by location and optionally IS codes."""
        stmt = select(TestingLab).where(TestingLab.bis_recognized == True)

        if city:
            stmt = stmt.where(TestingLab.city.ilike(f"%{city}%"))

        if state:
            stmt = stmt.where(TestingLab.state.ilike(f"%{state}%"))

        if is_codes:
            # Find labs covering ANY of the provided IS codes
            conditions = [TestingLab.is_codes_covered.op("@>")([code]) for code in is_codes]
            from sqlalchemy import or_
            stmt = stmt.where(or_(*conditions))

        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(self, lab_id: str) -> Optional[TestingLab]:
        """Get lab by ID."""
        stmt = select(TestingLab).where(TestingLab.lab_id == lab_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class QcoRepository:
    """Repository for QCO product queries."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_by_hsn(self, hsn_code: str) -> List[QcoProduct]:
        """Find QCO products by HSN code."""
        stmt = select(QcoProduct).where(QcoProduct.hsn_code == hsn_code)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_by_is_code(self, is_code: str) -> List[QcoProduct]:
        """Find QCO products requiring a specific IS code."""
        stmt = select(QcoProduct).where(
            QcoProduct.applicable_is_codes.op("@>")([is_code]),
            QcoProduct.mandatory == True,
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_by_product_description(
        self, description: str, limit: int = 20
    ) -> List[QcoProduct]:
        """Search QCO products by product description (ILIKE)."""
        stmt = select(QcoProduct).where(
            QcoProduct.product_description.ilike(f"%{description}%"),
            QcoProduct.mandatory == True,
        ).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_schemes(self) -> List[SchemeType]:
        """Get all unique schemes."""
        stmt = select(QcoProduct.scheme).distinct()
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class FeeRepository:
    """Repository for certification fee queries."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_fees_by_scheme(self, scheme: SchemeType) -> List[CertificationFee]:
        """Get all fees for a scheme."""
        stmt = (
            select(CertificationFee)
            .where(
                CertificationFee.scheme == scheme,
                CertificationFee.effective_from <= func.current_date(),
                (CertificationFee.effective_to.is_(None))
                | (CertificationFee.effective_to >= func.current_date()),
            )
            .order_by(CertificationFee.fee_category, CertificationFee.fee_name)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_fee(self, scheme: SchemeType, fee_name: str) -> Optional[CertificationFee]:
        """Get specific fee."""
        stmt = select(CertificationFee).where(
            CertificationFee.scheme == scheme,
            CertificationFee.fee_name == fee_name,
            CertificationFee.effective_from <= func.current_date(),
            (CertificationFee.effective_to.is_(None))
            | (CertificationFee.effective_to >= func.current_date()),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class LabTestingRepository:
    """Repository for lab testing estimates."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_is_code(self, is_code: str) -> Optional[LabTestingEstimate]:
        """Get testing estimate by IS code."""
        stmt = select(LabTestingEstimate).where(LabTestingEstimate.is_code == is_code)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_is_codes(self, is_codes: List[str]) -> List[LabTestingEstimate]:
        """Get testing estimates for multiple IS codes."""
        stmt = select(LabTestingEstimate).where(LabTestingEstimate.is_code.in_(is_codes))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class HallmarkingRepository:
    """Repository for hallmarking info."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_gold_grades(self) -> List[HallmarkingInfo]:
        """Get gold purity grades."""
        stmt = select(HallmarkingInfo).where(HallmarkingInfo.category == "gold")
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_silver_grades(self) -> List[HallmarkingInfo]:
        """Get silver purity grades."""
        stmt = select(HallmarkingInfo).where(HallmarkingInfo.category == "silver")
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_grade(self, category: str, grade: str) -> Optional[HallmarkingInfo]:
        """Get specific grade info."""
        stmt = select(HallmarkingInfo).where(
            HallmarkingInfo.category == category, HallmarkingInfo.grade == grade
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class ComplaintRepository:
    """Repository for complaint types."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all(self) -> List[ComplaintType]:
        """Get all complaint types."""
        stmt = select(ComplaintType).order_by(ComplaintType.type_name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_code(self, type_code: str) -> Optional[ComplaintType]:
        """Get complaint type by code."""
        stmt = select(ComplaintType).where(ComplaintType.type_code == type_code)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()