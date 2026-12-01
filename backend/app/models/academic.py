from typing import Optional
from pydantic import BaseModel, Field


class DepartmentCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=20)
    name: str = Field(..., min_length=2, max_length=120)
    hod_name: Optional[str] = ""
    description: Optional[str] = ""


class DepartmentUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=2, max_length=20)
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    hod_name: Optional[str] = None
    description: Optional[str] = None


class AcademicYearCreate(BaseModel):
    department_id: str
    code: str = Field(..., min_length=2, max_length=15)
    name: str = Field(..., min_length=2, max_length=60)
    semester: int = Field(..., ge=1, le=10)
    shift_id: Optional[str] = None
    order: int = Field(1, ge=1, le=10)


class AcademicYearUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=2, max_length=15)
    name: Optional[str] = Field(None, min_length=2, max_length=60)
    semester: Optional[int] = Field(None, ge=1, le=10)
    shift_id: Optional[str] = None
    order: Optional[int] = Field(None, ge=1, le=10)


class DivisionCreate(BaseModel):
    department_id: str
    academic_year_id: str
    code: str = Field(..., min_length=2, max_length=20)
    name: str = Field(..., min_length=1, max_length=40)
    strength: int = Field(60, ge=1, le=300)
    shift_id: Optional[str] = None


class DivisionUpdate(BaseModel):
    academic_year_id: Optional[str] = None
    code: Optional[str] = Field(None, min_length=2, max_length=20)
    name: Optional[str] = Field(None, min_length=1, max_length=40)
    strength: Optional[int] = Field(None, ge=1, le=300)
    shift_id: Optional[str] = None


class BatchCreate(BaseModel):
    division_id: str
    academic_year_id: str
    code: str = Field(..., min_length=2, max_length=25)
    name: str = Field(..., min_length=1, max_length=40)
    strength: int = Field(20, ge=1, le=150)


class BatchUpdate(BaseModel):
    division_id: Optional[str] = None
    academic_year_id: Optional[str] = None
    code: Optional[str] = Field(None, min_length=2, max_length=25)
    name: Optional[str] = Field(None, min_length=1, max_length=40)
    strength: Optional[int] = Field(None, ge=1, le=150)
