# Authorization coverage and limits

The source has 206 API route-method entries; 201 use authentication dependencies. Each of these 201 was actually requested anonymously with a valid synthetic CSRF cookie/header and returned 401. The five public credential entry points are login, refresh, logout, invitation-info, and activate-invitation. They are public by design and still validate credentials/tokens/cookies.

`API_ROUTE_INVENTORY.csv` lists every route, module, handler, dependency names, CSRF dependency, anonymous result and per-route matrix limitation. Authentication coverage is not proof of correct authorization for every authenticated role.

| Surface | SUPER_ADMIN | ADMIN | USER/project member | Executed coverage |
|---|---|---|---|---|
| Projects / nested structure | Global project access | Own project plus granted applications | Active membership, granted applications and building assignment | HTTP regressions: original and added suites |
| Customers / dashboard / global search | All customers | Creator or accessible owned project; restrict returned projects | Assigned projects; summaries use building/application scope | Foreign admin, search inference, scoped summary regressions |
| Commercial records / PDF | Global within requested application | Owned projects within grant | Commercial document/price permissions and building/application scope | Direct ID, mutations, export/PDF and hidden-price tests |
| User management | Invite ADMIN or USER | Invite/manage own USER; grant only own applications | Cannot administer accounts | Invitation, fixed email, re-enable, session revocation tests |
| Setup tokens | Trusted account flows | Owned invited account/project | Pending invite only; no email replacement | Single use, resend rotation across both invite types, disabled status regressions |
| Catalogue / media / specs | Catalogue administration | Granted applications | Catalogue permission; internal/pricing redaction | Dynamic specs, variant/media permission and anonymous file tests |
| Sales targets | Global | Authored or assigned target; visible project actuals | Own assigned target and allowed permissions | Foreign target list/detail/CSV regression |
| Email delivery records | Global | Authored delivery from original dispatch audit | Own dispatch audit plus global permission | Foreign delivery list/retry regression |
| Serial inventory | Global | Shared unassigned stock; restrict assigned project/customer and product application | Global inventory permission still required | Foreign project serial list regression |

No claim is made that the complete positive/negative role, application, building and verb matrix was executed for every one of the 206 endpoints. Partners, warehouses and unassigned catalogue/inventory remain shared business resources in the existing architecture; approving that shared-resource policy and exercising all authenticated combinations remains a release gate. No broad tenant/schema redesign was performed.
