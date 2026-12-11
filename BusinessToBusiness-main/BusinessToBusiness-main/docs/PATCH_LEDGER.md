# Patch ledger

All functional patches retain the established architecture and API names. No new schema or migration was added.

## backend/app/api.py

Original problem/impact: Missing ADMIN application checks without headers; foreign customer search/dashboard entries; scoped customer summary/financial leaks; overbroad invite grants/resends and unlocked account resend.

Change: Apply owned/granted project IDs, scoped counts and commercial redaction, authoritative customer search predicates and app-grant checks; retain membership scope on resend and revoke both invite types under account lock.

Migration required: No; deploy existing head 0014. Validation: test_v5012_audit.py and retained RBAC/customer access tests; final backend/frontend suites passed.

## backend/app/release4_api.py

Original problem/impact: Sales targets, actuals, email delivery records and assigned serial inventory could cross administrator ownership.

Change: Restrict target list/detail/CSV and actuals; derive existing email authorship from original audit records; scope serial query and validate new serial customer/project/product workspace. Legacy emails without dispatch-author audit are SUPER_ADMIN-only.

Migration required: No; deploy existing head 0014. Validation: Target/email/serial regressions and retained workflow tests; final backend/frontend suites passed.

## backend/app/release5_api.py

Original problem/impact: Spec creation omitted application authorization/family existence validation; activation did not revoke every invite type or check reduced membership application scope.

Change: Authorize requested specification application; reject missing/mismatched family; invalidate all pending invite types on either activation path and check invitation membership scope.

Migration required: No; deploy existing head 0014. Validation: Spec scope and cross-flow invitation tests; retained typed spec/invite tests; final backend/frontend suites passed.

## backend/app/onboarding.py

Original problem/impact: Production onboarding could email plaintext temporary passwords; ADMIN could grant another application; invitation invalidation covered only project invitations.

Change: Reject production temporary-password flow before assignment mutation and again before dispatch; use setup links; check grant scope; include invited role in email; revoke both invite types. Development-only temporary flows are retained.

Migration required: No; deploy existing head 0014. Validation: Production-no-account-created, grant scope, resend rotation and retained onboarding tests; final backend/frontend suites passed.

## backend/app/pdf.py

Original problem/impact: Quotation lacked project owner attribution.

Change: Use the project owner for Prepared By, independent of requesting/downloading user. Existing pagination/layout retained.

Migration required: No; deploy existing head 0014. Validation: Owner-not-downloader PDF regression; all original PDF tests; rendered all three synthetic quotation pages; final backend/frontend suites passed.

## frontend/src/pages/ProductsPage.tsx

Original problem/impact: First variant failure followed by retry created another product family.

Change: Keep saved family ID and draft; disable saved family fields; retry only the variant; prevent duplicate concurrent submissions.

Migration required: No; deploy existing head 0014. Validation: ProductsPage.test.tsx uses failed variant then corrected retry and asserts one family request; final backend/frontend suites passed.

## frontend/src/styles.css

Original problem/impact: Legacy .step span minimum width stretched wizard badges to 105px and clipped progress labels.

Change: Set inquiry badge minimum width to 36px and allow progress-label wrapping.

Migration required: No; deploy existing head 0014. Validation: Final TypeScript/Vite build; browser measured all five badges at 36px at 360/390/768/1024/1440; desktop/mobile screenshots inspected; final backend/frontend suites passed.

## New tests

`backend/tests/test_v5012_audit.py`: 15 additive regressions, including all 201 authenticated routes rejecting anonymous requests. `frontend/src/pages/ProductsPage.test.tsx`: one additive retry regression. No baseline tests were removed.

## Files changed or added relative to the supplied ZIP

- `backend/app/__pycache__/__init__.cpython-312.pyc`
- `backend/app/__pycache__/advanced_services.cpython-312.pyc`
- `backend/app/__pycache__/api.cpython-312.pyc`
- `backend/app/__pycache__/arcot_import.cpython-312.pyc`
- `backend/app/__pycache__/bootstrap.cpython-312.pyc`
- `backend/app/__pycache__/catalog_api.cpython-312.pyc`
- `backend/app/__pycache__/config.cpython-312.pyc`
- `backend/app/__pycache__/db.cpython-312.pyc`
- `backend/app/__pycache__/deps.cpython-312.pyc`
- `backend/app/__pycache__/main.cpython-312.pyc`
- `backend/app/__pycache__/media_access.cpython-312.pyc`
- `backend/app/__pycache__/media_storage.cpython-312.pyc`
- `backend/app/__pycache__/models.cpython-312.pyc`
- `backend/app/__pycache__/onboarding.cpython-312.pyc`
- `backend/app/__pycache__/operations_api.cpython-312.pyc`
- `backend/app/__pycache__/pdf.cpython-312.pyc`
- `backend/app/__pycache__/pdf_format.cpython-312.pyc`
- `backend/app/__pycache__/release4_api.cpython-312.pyc`
- `backend/app/__pycache__/release503_api.cpython-312.pyc`
- `backend/app/__pycache__/release5_api.cpython-312.pyc`
- `backend/app/__pycache__/release_api.cpython-312.pyc`
- `backend/app/__pycache__/reports_TableFormat.cpython-312.pyc`
- `backend/app/__pycache__/reports_api.cpython-312.pyc`
- `backend/app/__pycache__/security.cpython-312.pyc`
- `backend/app/__pycache__/services.cpython-312.pyc`
- `backend/app/__pycache__/workspace_api.cpython-312.pyc`
- `backend/app/api.py`
- `backend/app/onboarding.py`
- `backend/app/pdf.py`
- `backend/app/release4_api.py`
- `backend/app/release5_api.py`
- `backend/migrations/versions/__pycache__/0012_customer_access_lifecycle.cpython-312.pyc`
- `backend/migrations/versions/__pycache__/0013_admin_rbac_account_invitations.cpython-312.pyc`
- `backend/migrations/versions/__pycache__/0014_customer_ownership_hardening.cpython-312.pyc`
- `backend/scripts/__pycache__/check_cob_models.cpython-312.pyc`
- `backend/scripts/__pycache__/import_cob_variant_images.cpython-312.pyc`
- `backend/static/assets/AccountManagementPage-Btt6hJ1D.js`
- `backend/static/assets/AccountManagementPage-CuRva9dy.js`
- `backend/static/assets/ActivationPage-BJQpSZxN.js`
- `backend/static/assets/ActivationPage-BhB3rR7N.js`
- `backend/static/assets/ApprovalsPage-CB6TPlsn.js`
- `backend/static/assets/ApprovalsPage-Dmlwtpbh.js`
- `backend/static/assets/AuditPage-DMKZ7MG1.js`
- `backend/static/assets/AuditPage-OFCiuR36.js`
- `backend/static/assets/BuildingDetailPage-B8O8qAiL.js`
- `backend/static/assets/BuildingDetailPage-CCZu2ysq.js`
- `backend/static/assets/CataloguePage-BWJyr1Zi.js`
- `backend/static/assets/CataloguePage-Bm8Na0uV.js`
- `backend/static/assets/ChangePasswordPage-Dx6cFqKs.js`
- `backend/static/assets/ChangePasswordPage-DzwNBdvn.js`
- `backend/static/assets/CommercialOperationsPage-1zqr1TOc.js`
- `backend/static/assets/CommercialOperationsPage-dmYMM4mK.js`
- `backend/static/assets/CreateInquiryPage-CPrcpoxX.js`
- `backend/static/assets/CreateInquiryPage-SSmHyH48.js`
- `backend/static/assets/CustomerDetailPage-BWJI7-ks.js`
- `backend/static/assets/CustomerDetailPage-Ck8no66R.js`
- `backend/static/assets/CustomersPage-Bm5IUlLY.js`
- `backend/static/assets/CustomersPage-BrWQEgDM.js`
- `backend/static/assets/DashboardPage-CSfvmwch.js`
- `backend/static/assets/DashboardPage-DtOu7nER.js`
- `backend/static/assets/FloorDetailPage-CP1ouMsA.js`
- `backend/static/assets/FloorDetailPage-r7g-7KNG.js`
- `backend/static/assets/InquiriesPage-B9UHgduR.js`
- `backend/static/assets/InquiriesPage-Z1ihkYjn.js`
- `backend/static/assets/InquiryDetailPage-C9Xu7V97.js`
- `backend/static/assets/InquiryDetailPage-CUHN2UT-.js`
- `backend/static/assets/InvoiceDetailPage-DAP-NCvw.js`
- `backend/static/assets/InvoiceDetailPage-Dl3J0kbr.js`
- `backend/static/assets/InvoicesPage-B08y0EQX.js`
- `backend/static/assets/InvoicesPage-x51MR6wD.js`
- `backend/static/assets/OperationsPage-Bc7x7IbB.js`
- `backend/static/assets/OperationsPage-D4XzWxyV.js`
- `backend/static/assets/OrderDetailPage-Cd5ymtKt.js`
- `backend/static/assets/OrderDetailPage-woxSpgZ6.js`
- `backend/static/assets/OrdersPage-TPMrorZL.js`
- `backend/static/assets/OrdersPage-t13e6YJv.js`
- `backend/static/assets/ProductDetailPage-Aa7Ml3L2.js`
- `backend/static/assets/ProductDetailPage-DJASqE2g.js`
- `backend/static/assets/ProductDetailPage-pcwbMlPr.css`
- `backend/static/assets/ProductsPage-BYiMWCgZ.js`
- `backend/static/assets/ProductsPage-erpmh9hP.js`
- `backend/static/assets/ProjectAccess-CCq93-j3.js`
- `backend/static/assets/ProjectAccess-DIDDpE5x.js`
- `backend/static/assets/ProjectDetailPage-C2ZFuc_C.js`
- `backend/static/assets/ProjectDetailPage-pMYdSlXd.js`
- `backend/static/assets/ProjectDocumentsPage-CnL8H_Xy.js`
- `backend/static/assets/ProjectDocumentsPage-GlFEtVYi.js`
- `backend/static/assets/ProjectsPage-9Ej8oTwU.js`
- `backend/static/assets/ProjectsPage-CShftaQx.js`
- `backend/static/assets/QuotationDetailPage-BRxxqFU4.js`
- `backend/static/assets/QuotationDetailPage-D72WqSr_.js`
- `backend/static/assets/QuotationsPage-BmlOpSj2.js`
- `backend/static/assets/QuotationsPage-x0q7lkRx.js`
- `backend/static/assets/RequestProductsPage-B1fVWBgo.js`
- `backend/static/assets/RequestProductsPage-BN56tHZu.js`
- `backend/static/assets/RoomDetailPage-B5isWVmO.js`
- `backend/static/assets/RoomDetailPage-Dc2I_K-m.js`
- `backend/static/assets/RoomEditor-BmFMgqj4.js`
- `backend/static/assets/RoomEditor-C_ogw_8C.js`
- `backend/static/assets/SettingsPage-CVQ2iMPC.js`
- `backend/static/assets/SettingsPage-Dbt_xKYT.js`
- `backend/static/assets/arrow-up-right-BKI-KxtP.js`
- `backend/static/assets/arrow-up-right-CmGDMoFQ.js`
- `backend/static/assets/chevron-down-CIo-SCEZ.js`
- `backend/static/assets/chevron-down-DC3-cpl-.js`
- `backend/static/assets/chevron-left-C42q-qMM.js`
- `backend/static/assets/chevron-left-DvDNdyf0.js`
- `backend/static/assets/download-CyqHca6W.js`
- `backend/static/assets/download-D1T_9HPT.js`
- `backend/static/assets/file-spreadsheet-CDpy_Y5t.js`
- `backend/static/assets/file-spreadsheet-CGYv2HCa.js`
- `backend/static/assets/index-BJTLE4oL.css`
- `backend/static/assets/index-Bb-ZPp4e.css`
- `backend/static/assets/index-CI1NQEv0.js`
- `backend/static/assets/index-Dr1PiI7k.js`
- `backend/static/assets/layers-BX_ypYZN.js`
- `backend/static/assets/layers-CM6DSr4c.js`
- `backend/static/assets/map-pin-C48MXys1.js`
- `backend/static/assets/map-pin-CTDrbvwJ.js`
- `backend/static/assets/package-plus-CtP0G1v8.js`
- `backend/static/assets/package-plus-i45rnERV.js`
- `backend/static/assets/pencil-5HKQ3XLX.js`
- `backend/static/assets/pencil-BToKm8n3.js`
- `backend/static/assets/phone-Blk2y-12.js`
- `backend/static/assets/phone-C0wlTWgW.js`
- `backend/static/assets/refresh-cw-Dh-djlRR.js`
- `backend/static/assets/refresh-cw-xIeXaH86.js`
- `backend/static/assets/send-CsEXw6bc.js`
- `backend/static/assets/send-DT1ddidT.js`
- `backend/static/assets/trash-2-BTeg4nKL.js`
- `backend/static/assets/trash-2-Dz1YN6DX.js`
- `backend/static/assets/upload-CInDaw0L.js`
- `backend/static/assets/upload-C_Qqaas3.js`
- `backend/static/index.html`
- `backend/tests/__pycache__/__init__.cpython-312.pyc`
- `backend/tests/__pycache__/conftest.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/seed_fixture.cpython-312.pyc`
- `backend/tests/__pycache__/test_access_migration.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/test_admin_rbac_migration.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/test_customer_access.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/test_customer_ownership_migration.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/test_deployment_rbac.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/test_media_storage.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/test_pdf_documents.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/test_release506.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/test_v5012_audit.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/__pycache__/test_workflow.cpython-312-pytest-8.4.2.pyc`
- `backend/tests/test-media/documents/5c5d9705-a897-462f-8a9b-793f9a7f4017/2b7b83eec49219f81d5234d9a9a05418cf460783.png`
- `backend/tests/test-media/fixtures/products/led-downlight-primary.png`
- `backend/tests/test-media/fixtures/products/led-panel-front.png`
- `backend/tests/test-media/fixtures/products/led-panel-primary.png`
- `backend/tests/test-media/lighting/Ceiling-Fan-Smart-Series_5966b675-5114-41a4-b5eb-97f511fca3c4/ee373dc10c81ea3d-image-1.png`
- `backend/tests/test-media/lighting/LED-Panel-Light-36W_e3e7bc6e-b0fb-4971-a688-6fb1899b970a/3f596ce619eed1ec-image-1.png`
- `backend/tests/test-media/lighting/LED-Panel-Media-Regression_479ba96a-aa85-4286-b200-d7e232faff6b/ad113ef86e429729-image-3.png`
- `backend/tests/test-media/lighting/LED-Panel-Media-Regression_479ba96a-aa85-4286-b200-d7e232faff6b/aeabd32651ad1eda-image-1.png`
- `backend/tests/test-media/lighting/LED-Panel-Media-Regression_479ba96a-aa85-4286-b200-d7e232faff6b/c619b821a4f7bff9-image-2.png`
- `backend/tests/test-media/lighting/Test-product-0_7cdac72c-c01d-41af-8cdf-ab2acf527176/b710f103eff6da59-image-1.png`
- `backend/tests/test.db`
- `backend/tests/test_v5012_audit.py`
- `docs/API_ROUTE_INVENTORY.csv`
- `frontend/src/pages/ProductsPage.test.tsx`
- `frontend/src/pages/ProductsPage.tsx`
- `frontend/src/styles.css`

Generated documentation and manifest changes are additional to this list.
