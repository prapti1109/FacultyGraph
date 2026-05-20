from pydantic import BaseModel, Field


class FacultyProfile(BaseModel):
    name: str = ""
    designation: str = ""
    qualification: str = ""
    email: str = ""
    department: str = ""
    profile_url: str = ""
    research_interests: str = ""
    country: str = ""
    has_completed_phd: bool = False
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
