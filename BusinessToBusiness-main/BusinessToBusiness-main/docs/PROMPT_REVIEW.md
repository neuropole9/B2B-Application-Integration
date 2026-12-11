# Review of the supplied audit request

The pasted 50-section text was explicitly identified by the user as their request and was used as the task scope. Attached historical prompts/reports were reference material, not independent authorization to deploy, email real users or alter external services.

The prompt correctly separates executed checks from unavailable external gates, preserves architecture/data/tests, requires fixed invite email and account ownership, rejects frontend-only authorization, and requires a clean source ZIP with checksums. Its desired acceptance matrix is broader than the available local environment can prove. This package therefore does not equate a deployable source layout or successful mocks with completed production acceptance.

Clarifications for future use: define shared partner/warehouse/inventory policy explicitly; supply disposable PostgreSQL/SMTP/Drive test accounts separately from source archives; specify Render service/region and a staging deployment target; require full authenticated route-by-route role/application/building/verb coverage; require visual tests for invitation and customer/project flows as well as product pages. None of these credentials were invented or embedded here.
