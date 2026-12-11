import {useState} from "react";
import {api} from "../../api/client";
import type {User} from "../../types";
import { Building2, Handshake, Hash, MapPin, Pencil, UserRound } from "lucide-react";
import type { Customer, ProjectBuilding, ProjectSummary } from "../../types";
import type { WizardData } from "./inquiryWizard.types";
import { Button, Card } from "../../components/UI";

export default function StepProjectClient({
  data,
  setData,
  customers,
  projects,
  buildings,
  onProject,
  onBuilding,
  inquiryNumber,
}: {
  data: WizardData;
  setData: (d: WizardData) => void;
  customers: Customer[];
  projects: ProjectSummary[];
  buildings: ProjectBuilding[];
  onProject: (id: string) => void;
  onBuilding: (id: string) => void;
  inquiryNumber?: string;
}) {
  const [account,setAccount]=useState<User|null>();
  const accountBlocked=Boolean(account&&account.role!=="USER");
  const [editingClient,setEditingClient]=useState(data.customerId === "__new__");
  const [lookupError,setLookupError]=useState('');
  const checkAccount=async()=>{try{const result=await api<{user:User|null}>(`/api/v1/users/lookup?email=${encodeURIComponent(data.portalAccess.email)}`);setAccount(result.user);setLookupError('')}catch(e){setLookupError(e instanceof Error?e.message:'Lookup failed')}};
  const patch = (x: Partial<WizardData>) => setData({ ...data, ...x });
  const nc = (k: string, v: string) =>
    setData({ ...data, customerDetailsDirty: data.customerId !== "__new__", newCustomer: { ...data.newCustomer, [k]: v } });
  const partner = (k: string, v: string) =>
    setData({ ...data, partner: { ...data.partner, [k]: v } });
  const portal = (k: string, v: string | boolean | string[]) =>
    {if(k==='email'){setAccount(undefined);setData({...data,portalAccess:{...data.portalAccess,email:String(v),confirm_existing_user:false}})}else setData({ ...data, portalAccess: { ...data.portalAccess, [k]: v } });}
  const customerDraft=(customer?:Customer)=>({
    company_name:customer?.company_name||"", contact_person:customer?.contact_person||"",
    phone:customer?.phone||"", email:customer?.email||"", address:customer?.address||"",
    city:customer?.city||"", state:customer?.state||"",
  });
  const selectedCustomer=customers.find(customer=>customer.id===data.customerId);
  const chooseCustomer=(customerId:string)=>{
    const customer=customers.find(item=>item.id===customerId);
    setEditingClient(customerId==="__new__");
    setData({...data,customerId,projectId:"",buildingId:"",customerDetailsDirty:false,
      newCustomer:customerId==="__new__"?customerDraft():customerDraft(customer)});
  };
  const changeApplication=(application:"LIGHTING"|"AUTOMATION")=>{
    const hasProducts=data.floors.some(floor=>floor.rooms.some(room=>room.requirements.length));
    if(hasProducts&&!window.confirm("Changing the application removes the currently selected room products. Continue?"))return;
    setData({...data,application,
      floors:hasProducts?data.floors.map(floor=>({...floor,rooms:floor.rooms.map(room=>({...room,requirements:[]}))})):data.floors,
      portalAccess:{...data.portalAccess,application_access:[application]}});
  };

  return (
    <div className="wizard-step-content">
      <Card className="wizard-surface">
        <div className="wizard-surface-head">
          <div>
            <span className="eyebrow">Step 1 of 5</span>
            <h2>Project & Client Information</h2>
            <p>Set up the project, customer and optional partner details.</p>
          </div>
          <div className="document-number">
            <span className="document-number-icon">
              <Hash size={18} />
            </span>
            <span>
              <small>Inquiry Number</small>
              <input className="document-number-input" value={data.inquiryNumber}
                onChange={e=>patch({inquiryNumber:e.target.value})}
                placeholder={inquiryNumber || "Generated automatically"}/>
            </span>
          </div>
        </div>

        <section className="wizard-form-section">
          <div className="form-section-head">
            <span>
              <Building2 size={19} />
            </span>
            <div>
              <h3>Project information</h3>
              <p>Primary identity and physical site details.</p>
            </div>
          </div>
          <div className="form-grid three">
            <label>
              Application
              <select value={data.application} onChange={e=>changeApplication(e.target.value as "LIGHTING"|"AUTOMATION")}>
                <option value="LIGHTING">Lighting</option>
                <option value="AUTOMATION">Automation</option>
              </select>
            </label>
            <label>
              Existing project
              <select
                value={data.projectId}
                onChange={(e) => onProject(e.target.value)}
              >
                <option value="">Create a new project</option>
                {projects
                  .filter(
                    (p) =>
                      !data.customerId || p.customer_id === data.customerId,
                  )
                  .map((p) => (
                    <option value={p.id} key={p.id}>
                      {p.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Project Name *
              <input
                disabled={Boolean(data.projectId)}
                placeholder="Example: Alpha Tower"
                value={data.projectName}
                onChange={(e) => patch({ projectName: e.target.value })}
              />
            </label>
            <label>
              Site Location *
              <input
                placeholder="Address / site name"
                value={data.address}
                onChange={(e) => patch({ address: e.target.value })}
              />
            </label>
            {data.projectId && (
              <label>
                Existing building
                <select
                  value={data.buildingId}
                  onChange={(e) => onBuilding(e.target.value)}
                >
                  <option value="">Create a new building</option>
                  {buildings.map((b) => (
                    <option value={b.id} key={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label>
              Building / Tower
              <input
                disabled={Boolean(data.buildingId)}
                placeholder="Example: Villa, Tower A, or Block B"
                value={data.buildingName}
                onChange={(e) => patch({ buildingName: e.target.value })}
              />
            </label>
            <label>
              <MapPin size={14} /> City
              <input
                placeholder="City"
                value={data.city}
                onChange={(e) => patch({ city: e.target.value })}
              />
            </label>
            <label>
              State
              <input
                placeholder="State"
                value={data.state}
                onChange={(e) => patch({ state: e.target.value })}
              />
            </label>
          </div>
        </section>

        <section className="wizard-form-section">
          <div className="form-section-head">
            <span>
              <UserRound size={19} />
            </span>
            <div>
              <h3>Client information</h3>
              <p>
                Select an existing customer or create a new customer record.
              </p>
            </div>
          </div>
          <div className="form-grid three">
            <label>
              Client *
              <select
                value={data.customerId}
                onChange={(e) => chooseCustomer(e.target.value)}
              >
                <option value="">Select customer</option>
                {customers.map((c) => (
                  <option value={c.id} key={c.id}>
                    {c.company_name}
                  </option>
                ))}
                <option value="__new__">+ New Customer</option>
              </select>
            </label>
            {data.customerId === "__new__" && (
              <>
                <label>
                  Client Name *
                  <input
                    placeholder="Company / client name"
                    value={data.newCustomer.company_name}
                    onChange={(e) => nc("company_name", e.target.value)}
                  />
                </label>
                <label>
                  Contact Person
                  <input
                    placeholder="Primary contact"
                    value={data.newCustomer.contact_person}
                    onChange={(e) => nc("contact_person", e.target.value)}
                  />
                </label>
                <label>
                  Phone Number *
                  <input
                    placeholder="+91"
                    value={data.newCustomer.phone}
                    onChange={(e) => nc("phone", e.target.value)}
                  />
                </label>
                <label>
                  Email *
                  <input
                    type="email"
                    placeholder="name@company.com"
                    value={data.newCustomer.email}
                    onChange={(e) => nc("email", e.target.value)}
                  />
                </label>
                <label>
                  Address
                  <input
                    placeholder="Billing / office address"
                    value={data.newCustomer.address}
                    onChange={(e) => nc("address", e.target.value)}
                  />
                </label>
              </>
            )}
            {selectedCustomer && data.customerId !== "__new__" && (
              <div className="span-3 existing-client-editor">
                <div className="existing-client-editor-head">
                  <div><b>{selectedCustomer.company_name}</b><small>{selectedCustomer.contact_person||"No contact person"} · {selectedCustomer.email||"No email"}</small></div>
                  <Button type="button" variant="secondary" onClick={()=>setEditingClient(value=>!value)}><Pencil size={15}/>{editingClient?"Close edit":"Edit client details"}</Button>
                </div>
                {editingClient&&<div className="form-grid three">
                  <label>Client Name *<input value={data.newCustomer.company_name} onChange={e=>nc("company_name",e.target.value)}/></label>
                  <label>Contact Person<input value={data.newCustomer.contact_person} onChange={e=>nc("contact_person",e.target.value)}/></label>
                  <label>Phone Number<input value={data.newCustomer.phone} onChange={e=>nc("phone",e.target.value)}/></label>
                  <label>Email<input type="email" value={data.newCustomer.email} onChange={e=>nc("email",e.target.value)}/></label>
                  <label>Address<input value={data.newCustomer.address} onChange={e=>nc("address",e.target.value)}/></label>
                  <label>City<input value={data.newCustomer.city} onChange={e=>nc("city",e.target.value)}/></label>
                  <label>State<input value={data.newCustomer.state} onChange={e=>nc("state",e.target.value)}/></label>
                </div>}
              </div>
            )}
          </div>
        </section>

        <section className="wizard-form-section">
          <div className="form-section-head">
            <span>
              <UserRound size={19} />
            </span>
            <div>
              <h3>Customer Portal Access</h3>
              <p>
                Invite the customer securely. Passwords are never created or
                displayed by an administrator.
              </p>
            </div>
          </div>
          <label className="check-line">
            <input
              type="checkbox"
              checked={data.portalAccess.enabled}
              onChange={(e) => portal("enabled", e.target.checked)}
            />{" "}
            Create or update customer portal access
          </label>
          {data.portalAccess.enabled && (
            <div className="form-grid three">
              <label>
                Contact name *
                <input
                  value={data.portalAccess.contact_name}
                  onChange={(e) => portal("contact_name", e.target.value)}
                />
              </label>
              <label>
                Email address *
                <input
                  type="email"
                  value={data.portalAccess.email}
                  onChange={(e) => portal("email", e.target.value)}
                />
              </label>
              <label>
                Phone number
                <input
                  value={data.portalAccess.phone}
                  onChange={(e) => portal("phone", e.target.value)}
                />
              </label>
              <label>
                Customer role
                <select
                  value={data.portalAccess.customer_role}
                  onChange={(e) => portal("customer_role", e.target.value as "CUSTOMER" | "PROJECT_USER")}
                >
                  <option value="CUSTOMER">Customer</option>
                  <option value="PROJECT_USER">Project User</option>
                </select>
              </label>
              <label>
                Application access
                <select
                  value={data.portalAccess.application_access.join(",")}
                  onChange={(e) =>
                    portal("application_access", e.target.value.split(","))
                  }
                >
                  <option value="LIGHTING">Lighting</option>
                  <option value="AUTOMATION">Automation</option>
                  <option value="LIGHTING,AUTOMATION">
                    Lighting and Automation
                  </option>
                </select>
              </label>
              <label className="check-line">
                <input
                  type="checkbox"
                  checked={data.portalAccess.send_invitation}
                  onChange={(e) => portal("send_invitation", e.target.checked)}
                />{" "}
                Send invitation email
              </label>
<label>New-account onboarding<select disabled={!!account} value={data.portalAccess.onboarding_method||"SETUP_LINK"} onChange={e=>portal("onboarding_method",e.target.value)}><option value="SETUP_LINK">Email password setup link</option><option value="TEMPORARY_PASSWORD">Email temporary login credentials</option></select></label>
              <label>Customer access scope<select value={data.portalAccess.building_id||''} onChange={e=>portal('building_id',e.target.value)}><option value="">All buildings in this project</option>{buildings.map(b=><option key={b.id} value={b.id}>{b.name} only</option>)}</select></label>
              <button type="button" className="btn btn-secondary" onClick={checkAccount}>Check existing account</button>
              {lookupError&&<p role="alert">{lookupError}</p>}
              {account&&<p role={accountBlocked?"alert":undefined}>{account.name} · {account.email} · {account.role} · {account.status}{accountBlocked&&<> · This administrator, staff, or partner account cannot be used for customer portal access. Enter a separate customer email.</>}</p>}
              {account===null&&<p>No existing account found. A new customer account will be created.</p>}
              <label className="check-line span-3">
                <input
                  type="checkbox"
                  disabled={!account||accountBlocked}
                  checked={data.portalAccess.confirm_existing_user}
                  onChange={(e) =>
                    portal("confirm_existing_user", e.target.checked)
                  }
                />{" "}
                If this email already has an account, I confirm it is the
                intended customer and may receive this project access.
              </label>
              <label className="span-3">
                Optional invitation message
                <textarea
                  value={data.portalAccess.invitation_message}
                  onChange={(e) => portal("invitation_message", e.target.value)}
                />
              </label>
            </div>
          )}
        </section>

        <section className="wizard-form-section partner-section">
          <div className="form-section-head">
            <span>
              <Handshake size={19} />
            </span>
            <div>
              <h3>Optional partner</h3>
              <p>
                Link a channel or implementation partner only when applicable.
              </p>
            </div>
          </div>
          <div
            className="choice-row premium-choice"
            role="group"
            aria-label="Partner selection"
          >
            <button
              type="button"
              className={!data.partnerEnabled ? "selected" : ""}
              onClick={() => patch({ partnerEnabled: false })}
            >
              No partner
            </button>
            <button
              type="button"
              className={data.partnerEnabled ? "selected" : ""}
              onClick={() => patch({ partnerEnabled: true })}
            >
              Add partner
            </button>
          </div>
          {data.partnerEnabled && (
            <div className="form-grid two partner-fields-grid">
              <label>
                Business Name *
                <input
                  value={data.partner.business_name}
                  onChange={(e) => partner("business_name", e.target.value)}
                />
              </label>
              <label>
                Mobile Number *
                <input
                  value={data.partner.mobile}
                  onChange={(e) => partner("mobile", e.target.value)}
                />
              </label>
              <label>
                Email *
                <input
                  type="email"
                  value={data.partner.email}
                  onChange={(e) => partner("email", e.target.value)}
                />
              </label>
              <label>
                Address *
                <textarea
                  value={data.partner.address}
                  onChange={(e) => partner("address", e.target.value)}
                />
              </label>
            </div>
          )}
        </section>
      </Card>
    </div>
  );
}
