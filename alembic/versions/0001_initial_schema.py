"""initial schema: candidates, skills, candidate_skills, education, work_experience, resumes

Revision ID: 0001
Revises:
Create Date: 2024-06-01
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "candidates",
        sa.Column("candidate_id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(150)),
        sa.Column("email", sa.String(254)),
        sa.Column("phone_number", sa.String(30)),
        sa.Column("location", sa.String(150)),
        sa.Column("total_experience", sa.Float()),
        sa.Column("current_company", sa.String(150)),
        sa.Column("current_designation", sa.String(150)),
    )
    # Unique only where email is present: SQL Server allows a single NULL in a plain unique constraint.
    op.create_index(
        "uq_candidates_email", "candidates", ["email"], unique=True,
        mssql_where=sa.text("email IS NOT NULL"), sqlite_where=sa.text("email IS NOT NULL"),
    )
    op.create_index("ix_candidates_location", "candidates", ["location"])
    op.create_index("ix_candidates_total_experience", "candidates", ["total_experience"])
    op.create_index("ix_candidates_current_company", "candidates", ["current_company"])

    op.create_table(
        "skills",
        sa.Column("skill_id", sa.Integer(), primary_key=True),
        sa.Column("skill_name", sa.String(80), nullable=False),
    )
    op.create_index("ix_skills_skill_name", "skills", ["skill_name"], unique=True)

    op.create_table(
        "candidate_skills",
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidates.candidate_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("skill_id", sa.Integer(), sa.ForeignKey("skills.skill_id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("ix_candidate_skills_skill_id", "candidate_skills", ["skill_id"])

    op.create_table(
        "education",
        sa.Column("education_id", sa.Integer(), primary_key=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidates.candidate_id", ondelete="CASCADE"), nullable=False),
        sa.Column("degree", sa.String(150)),
        sa.Column("university", sa.String(200)),
        sa.Column("graduation_year", sa.Integer()),
    )
    op.create_index("ix_education_candidate_id", "education", ["candidate_id"])

    op.create_table(
        "work_experience",
        sa.Column("experience_id", sa.Integer(), primary_key=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidates.candidate_id", ondelete="CASCADE"), nullable=False),
        sa.Column("company_name", sa.String(150)),
        sa.Column("designation", sa.String(150)),
        sa.Column("start_date", sa.Date()),
        sa.Column("end_date", sa.Date()),
        sa.Column("description", sa.Text()),
    )
    op.create_index("ix_work_experience_candidate_id", "work_experience", ["candidate_id"])

    op.create_table(
        "resumes",
        sa.Column("resume_id", sa.Integer(), primary_key=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidates.candidate_id", ondelete="CASCADE")),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("file_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("uploaded_date", sa.DateTime(), nullable=False),
        sa.Column("parsing_status", sa.String(20), nullable=False),
        sa.Column("extraction_confidence", sa.Float()),
    )
    op.create_index("ix_resumes_candidate_id", "resumes", ["candidate_id"])
    op.create_index("ix_resumes_parsing_status", "resumes", ["parsing_status"])


def downgrade() -> None:
    for table in ["resumes", "work_experience", "education", "candidate_skills", "skills", "candidates"]:
        op.drop_table(table)
