from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone
import httpx
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")


# Define Models
class JobSearchRequest(BaseModel):
    skills: str
    location: str
    email: Optional[EmailStr] = None
    job_type: Optional[str] = None  # full-time, part-time, internship, remote
    experience_level: Optional[str] = None  # entry, mid, senior
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None

class Job(BaseModel):
    job_id: str
    title: str
    company: str
    location: str
    description: str
    job_type: Optional[str] = None
    salary: Optional[str] = None
    posted_date: Optional[str] = None
    apply_link: Optional[str] = None
    source: Optional[str] = None

class JobSearchResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    skills: str
    location: str
    email: Optional[str] = None
    jobs: List[Job]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    job_type: Optional[str] = None
    experience_level: Optional[str] = None
    salary_range: Optional[str] = None

class SavedJob(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    job_id: str
    title: str
    company: str
    location: str
    description: str
    job_type: Optional[str] = None
    salary: Optional[str] = None
    apply_link: Optional[str] = None
    saved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class SaveJobRequest(BaseModel):
    job_id: str
    title: str
    company: str
    location: str
    description: str
    job_type: Optional[str] = None
    salary: Optional[str] = None
    apply_link: Optional[str] = None


# Helper function to search jobs using JSearch API
async def search_jobs_jsearch(query: str, location: str, job_type: Optional[str] = None, 
                               experience_level: Optional[str] = None) -> List[Job]:
    try:
        api_key = os.environ.get('JSEARCH_API_KEY')
        if not api_key:
            raise HTTPException(status_code=500, detail="JSearch API key not configured")
        
        url = "https://jsearch.p.rapidapi.com/search"
        
        # Build search query
        search_query = f"{query} in {location}"
        if job_type and job_type != 'all':
            if job_type == 'internship':
                search_query += " internship"
            else:
                search_query += f" {job_type}"
        
        headers = {
            "X-RapidAPI-Key": api_key,
            "X-RapidAPI-Host": "jsearch.p.rapidapi.com"
        }
        
        params = {
            "query": search_query,
            "page": "1",
            "num_pages": "1"
        }
        
        if experience_level and experience_level != 'all':
            if experience_level == 'entry':
                params['employment_types'] = 'FULLTIME,PARTTIME,INTERN'
            elif experience_level == 'senior':
                params['job_requirements'] = 'more_than_3_years_experience'
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            
            jobs = []
            if 'data' in data:
                for job_data in data['data'][:20]:  # Limit to 20 jobs
                    job = Job(
                        job_id=job_data.get('job_id', str(uuid.uuid4())),
                        title=job_data.get('job_title', 'N/A'),
                        company=job_data.get('employer_name', 'N/A'),
                        location=(job_data.get('job_city') or location or 'N/A') + ', ' + (job_data.get('job_country') or ''),
                        description=job_data.get('job_description', 'No description available')[:500],
                        job_type=job_data.get('job_employment_type', 'N/A'),
                        salary=job_data.get('job_salary_period', 'Not specified'),
                        posted_date=job_data.get('job_posted_at_datetime_utc', 'N/A'),
                        apply_link=job_data.get('job_apply_link', job_data.get('job_google_link', '#')),
                        source='JSearch'
                    )
                    jobs.append(job)
            
            return jobs
    except httpx.HTTPError as e:
        logger.error(f"HTTP error occurred: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching jobs: {str(e)}")
    except Exception as e:
        logger.error(f"Error searching jobs: {e}")
        raise HTTPException(status_code=500, detail=f"Error searching jobs: {str(e)}")


# Helper function to send email
async def send_email(to_email: str, jobs: List[Job], search_query: str, location: str):
    try:
        smtp_email = os.environ.get('SMTP_EMAIL')
        smtp_password = os.environ.get('SMTP_PASSWORD')
        
        if not smtp_email or not smtp_password:
            raise HTTPException(status_code=500, detail="Email credentials not configured")
        
        # Create email content
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"Job Search Results: {search_query} in {location}"
        msg['From'] = smtp_email
        msg['To'] = to_email
        
        # Create HTML email body
        html_content = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 800px; margin: 0 auto; padding: 20px; }}
                .header {{ background-color: #4F46E5; color: white; padding: 20px; text-align: center; }}
                .job-card {{ border: 1px solid #ddd; margin: 20px 0; padding: 15px; border-radius: 8px; }}
                .job-title {{ color: #4F46E5; font-size: 18px; font-weight: bold; }}
                .company {{ color: #666; font-size: 14px; }}
                .apply-btn {{ background-color: #4F46E5; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; display: inline-block; margin-top: 10px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Your Job Search Results</h1>
                    <p>Search: {search_query} | Location: {location}</p>
                </div>
                <p>Hello! Here are the job opportunities matching your search criteria:</p>
        """
        
        for job in jobs[:10]:  # Send top 10 jobs in email
            html_content += f"""
                <div class="job-card">
                    <div class="job-title">{job.title}</div>
                    <div class="company">{job.company} - {job.location}</div>
                    <p><strong>Type:</strong> {job.job_type or 'N/A'} | <strong>Salary:</strong> {job.salary or 'Not specified'}</p>
                    <p>{job.description[:200]}...</p>
                    <a href="{job.apply_link}" class="apply-btn">Apply Now</a>
                </div>
            """
        
        html_content += f"""
                <p>Total jobs found: {len(jobs)}</p>
                <p>Best of luck with your job search!</p>
            </div>
        </body>
        </html>
        """
        
        part = MIMEText(html_content, 'html')
        msg.attach(part)
        
        # Send email via Gmail SMTP
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(smtp_email, smtp_password)
            server.send_message(msg)
        
        logger.info(f"Email sent successfully to {to_email}")
    except Exception as e:
        logger.error(f"Error sending email: {e}")
        raise HTTPException(status_code=500, detail=f"Error sending email: {str(e)}")


# Routes
@api_router.post("/search-jobs", response_model=JobSearchResponse)
async def search_jobs(request: JobSearchRequest):
    try:
        # Search for jobs
        jobs = await search_jobs_jsearch(
            request.skills, 
            request.location, 
            request.job_type,
            request.experience_level
        )
        
        # Create search record
        salary_range = None
        if request.salary_min or request.salary_max:
            salary_range = f"${request.salary_min or 0} - ${request.salary_max or 'any'}"
        
        search_result = JobSearchResponse(
            skills=request.skills,
            location=request.location,
            email=request.email,
            jobs=jobs,
            job_type=request.job_type,
            experience_level=request.experience_level,
            salary_range=salary_range
        )
        
        # Save search to database
        doc = search_result.model_dump()
        doc['timestamp'] = doc['timestamp'].isoformat()
        await db.job_searches.insert_one(doc)
        
        # Send email if email provided
        if request.email and jobs:
            try:
                await send_email(request.email, jobs, request.skills, request.location)
            except Exception as e:
                logger.error(f"Failed to send email: {e}")
                # Continue even if email fails
        
        return search_result
    except Exception as e:
        logger.error(f"Error in search_jobs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.post("/save-job", response_model=SavedJob)
async def save_job(request: SaveJobRequest):
    try:
        saved_job = SavedJob(**request.model_dump())
        
        doc = saved_job.model_dump()
        doc['saved_at'] = doc['saved_at'].isoformat()
        
        await db.saved_jobs.insert_one(doc)
        
        return saved_job
    except Exception as e:
        logger.error(f"Error saving job: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.get("/saved-jobs", response_model=List[SavedJob])
async def get_saved_jobs():
    try:
        saved_jobs = await db.saved_jobs.find({}, {"_id": 0}).sort("saved_at", -1).to_list(100)
        
        for job in saved_jobs:
            if isinstance(job['saved_at'], str):
                job['saved_at'] = datetime.fromisoformat(job['saved_at'])
        
        return saved_jobs
    except Exception as e:
        logger.error(f"Error fetching saved jobs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.delete("/saved-jobs/{job_id}")
async def delete_saved_job(job_id: str):
    try:
        result = await db.saved_jobs.delete_one({"job_id": job_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Job not found")
        return {"message": "Job deleted successfully"}
    except Exception as e:
        logger.error(f"Error deleting job: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.get("/search-history", response_model=List[JobSearchResponse])
async def get_search_history():
    try:
        searches = await db.job_searches.find({}, {"_id": 0}).sort("timestamp", -1).to_list(50)
        
        for search in searches:
            if isinstance(search['timestamp'], str):
                search['timestamp'] = datetime.fromisoformat(search['timestamp'])
        
        return searches
    except Exception as e:
        logger.error(f"Error fetching search history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()