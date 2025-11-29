import requests
import sys
import json
from datetime import datetime

class JobSearchAPITester:
    def __init__(self, base_url="https://talentmatch-69.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def run_test(self, name, method, endpoint, expected_status, data=None, params=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, params=params, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=30)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json() if response.content else {}
                except:
                    response_data = {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_detail = response.json() if response.content else {"error": "No response content"}
                    print(f"   Error details: {error_detail}")
                except:
                    print(f"   Response text: {response.text}")
                response_data = {}

            self.test_results.append({
                "test_name": name,
                "method": method,
                "endpoint": endpoint,
                "expected_status": expected_status,
                "actual_status": response.status_code,
                "success": success,
                "response_size": len(response.content) if response.content else 0
            })

            return success, response_data

        except requests.exceptions.Timeout:
            print(f"❌ Failed - Request timeout (30s)")
            self.test_results.append({
                "test_name": name,
                "method": method,
                "endpoint": endpoint,
                "expected_status": expected_status,
                "actual_status": "TIMEOUT",
                "success": False,
                "error": "Request timeout"
            })
            return False, {}
        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            self.test_results.append({
                "test_name": name,
                "method": method,
                "endpoint": endpoint,
                "expected_status": expected_status,
                "actual_status": "ERROR",
                "success": False,
                "error": str(e)
            })
            return False, {}

    def test_job_search_basic(self):
        """Test basic job search functionality"""
        success, response = self.run_test(
            "Basic Job Search",
            "POST",
            "search-jobs",
            200,
            data={
                "skills": "Python Developer",
                "location": "New York"
            }
        )
        
        if success and response:
            jobs_count = len(response.get('jobs', []))
            print(f"   Found {jobs_count} jobs")
            if jobs_count > 0:
                print(f"   Sample job: {response['jobs'][0].get('title', 'N/A')}")
            return response.get('id'), jobs_count > 0
        return None, False

    def test_job_search_with_filters(self):
        """Test job search with filters"""
        success, response = self.run_test(
            "Job Search with Filters",
            "POST",
            "search-jobs",
            200,
            data={
                "skills": "Software Engineer",
                "location": "Remote",
                "job_type": "full-time",
                "experience_level": "mid",
                "salary_min": 50000,
                "salary_max": 100000
            }
        )
        
        if success and response:
            jobs_count = len(response.get('jobs', []))
            print(f"   Found {jobs_count} jobs with filters")
            return jobs_count > 0
        return False

    def test_job_search_with_email(self):
        """Test job search with email functionality"""
        success, response = self.run_test(
            "Job Search with Email",
            "POST",
            "search-jobs",
            200,
            data={
                "skills": "Data Scientist",
                "location": "California",
                "email": "test@example.com"
            }
        )
        
        if success and response:
            jobs_count = len(response.get('jobs', []))
            print(f"   Found {jobs_count} jobs, email should be sent")
            return jobs_count > 0
        return False

    def test_save_job(self):
        """Test saving a job"""
        success, response = self.run_test(
            "Save Job",
            "POST",
            "save-job",
            200,
            data={
                "job_id": "test_job_123",
                "title": "Test Software Engineer",
                "company": "Test Company",
                "location": "Test City",
                "description": "Test job description for testing purposes",
                "job_type": "full-time",
                "salary": "$80,000 - $100,000",
                "apply_link": "https://example.com/apply"
            }
        )
        
        if success and response:
            saved_job_id = response.get('job_id')
            print(f"   Saved job with ID: {saved_job_id}")
            return saved_job_id
        return None

    def test_get_saved_jobs(self):
        """Test retrieving saved jobs"""
        success, response = self.run_test(
            "Get Saved Jobs",
            "GET",
            "saved-jobs",
            200
        )
        
        if success and isinstance(response, list):
            jobs_count = len(response)
            print(f"   Retrieved {jobs_count} saved jobs")
            return jobs_count, response
        return 0, []

    def test_delete_saved_job(self, job_id):
        """Test deleting a saved job"""
        if not job_id:
            print("⚠️  Skipping delete test - no job ID provided")
            return False
            
        success, response = self.run_test(
            "Delete Saved Job",
            "DELETE",
            f"saved-jobs/{job_id}",
            200
        )
        
        if success:
            print(f"   Successfully deleted job {job_id}")
        return success

    def test_get_search_history(self):
        """Test retrieving search history"""
        success, response = self.run_test(
            "Get Search History",
            "GET",
            "search-history",
            200
        )
        
        if success and isinstance(response, list):
            history_count = len(response)
            print(f"   Retrieved {history_count} search history entries")
            return history_count
        return 0

    def test_invalid_endpoints(self):
        """Test invalid endpoints return proper errors"""
        success, response = self.run_test(
            "Invalid Endpoint",
            "GET",
            "nonexistent-endpoint",
            404
        )
        return success

def main():
    print("🚀 Starting Job Search API Tests")
    print("=" * 50)
    
    tester = JobSearchAPITester()
    
    # Test basic job search
    search_id, has_jobs = tester.test_job_search_basic()
    
    # Test job search with filters
    tester.test_job_search_with_filters()
    
    # Test job search with email
    tester.test_job_search_with_email()
    
    # Test save job functionality
    saved_job_id = tester.test_save_job()
    
    # Test get saved jobs
    saved_count, saved_jobs = tester.test_get_saved_jobs()
    
    # Test delete saved job (if we have a job to delete)
    if saved_job_id:
        tester.test_delete_saved_job(saved_job_id)
    
    # Test search history
    history_count = tester.test_get_search_history()
    
    # Test invalid endpoints
    tester.test_invalid_endpoints()
    
    # Print final results
    print("\n" + "=" * 50)
    print("📊 TEST SUMMARY")
    print("=" * 50)
    print(f"Tests Run: {tester.tests_run}")
    print(f"Tests Passed: {tester.tests_passed}")
    print(f"Success Rate: {(tester.tests_passed/tester.tests_run)*100:.1f}%")
    
    # Print detailed results
    print("\n📋 DETAILED RESULTS:")
    for result in tester.test_results:
        status = "✅ PASS" if result['success'] else "❌ FAIL"
        print(f"{status} {result['test_name']} - {result['method']} {result['endpoint']}")
        if not result['success'] and 'error' in result:
            print(f"     Error: {result['error']}")
    
    # Check critical functionality
    critical_issues = []
    if not has_jobs:
        critical_issues.append("Job search not returning results")
    if saved_count == 0 and saved_job_id:
        critical_issues.append("Save job functionality may not be working")
    if history_count == 0:
        critical_issues.append("Search history not being recorded")
    
    if critical_issues:
        print(f"\n⚠️  CRITICAL ISSUES FOUND:")
        for issue in critical_issues:
            print(f"   - {issue}")
    
    return 0 if tester.tests_passed == tester.tests_run else 1

if __name__ == "__main__":
    sys.exit(main())