import {useRef} from 'react'
import {AccessDispatch} from '../components/ProjectAccess'
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, patch, post } from "../api/client";
import type {
  BuildingDetail,
  Customer,
  Inquiry,
  Product,
  ProjectBuilding,
  ProjectSummary,
} from "../types";
import { Button, Notice, PageTitle } from "../components/UI";
import { ChevronLeft, ChevronRight, Save } from "lucide-react";
import InquiryWizardStepper from "../features/inquiries/InquiryWizardStepper";
import StepProjectClient from "../features/inquiries/StepProjectClient";
import StepProjectStructure from "../features/inquiries/StepProjectStructure";
import StepRoomProducts from "../features/inquiries/StepRoomProducts";
import StepBOQ, { aggregate } from "../features/inquiries/StepBOQ";
import StepReview from "../features/inquiries/StepReview";
import {
  emptyWizard,
  key,
  validateWizard,
  type WizardData,
} from "../features/inquiries/inquiryWizard.types";

export default function CreateInquiryPage() {
  const { workspace = "lighting", id } = useParams();
  const activeWorkspace = workspace.toUpperCase() as "LIGHTING" | "AUTOMATION";
  const nav = useNavigate();
  const [search] = useSearchParams();
  const [step, setStep] = useState(1);
  const initial = emptyWizard();
  initial.application = activeWorkspace;
  initial.portalAccess.application_access = [activeWorkspace];
  const [data, setData] = useState<WizardData>(initial);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [buildings, setBuildings] = useState<ProjectBuilding[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [draftId, setDraftId] = useState<string | undefined>(id);
  const [number, setNumber] = useState<string>();
  const [invitationCreated, setInvitationCreated] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{
    kind: "success" | "error" | "warning";
    text: string;
  }>();
  const [loading, setLoading] = useState(Boolean(id));
  const [dirty, setDirty] = useState(false);
  const updateData: typeof setData = (updater) => {
    setDirty(true);
    setData(updater);
  };
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (!dirty) return;
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  useEffect(() => {
    Promise.all([
      api<Customer[]>(`/api/v1/customers?workspace=${activeWorkspace}`),
      api<ProjectSummary[]>(`/api/v1/projects?workspace=${activeWorkspace}`),
    ])
      .then(([c, p]) => {
        setCustomers(c);
        setProjects(p);
        setData((current) => ({
          ...current,
          application: activeWorkspace,
          portalAccess: {
            ...current.portalAccess,
            application_access: [activeWorkspace],
          },
        }));
        if (id) return;
        const projectId = search.get("project_id") || "";
        const project = p.find((item) => item.id === projectId);
        const customerId=project?.customer_id||search.get("customer_id")||"";
        const customer=c.find(item=>item.id===customerId);
        setData((current) => ({
          ...current,
          customerId:customerId||current.customerId,
          customerDetailsDirty:false,
          newCustomer:customer?{
            company_name:customer.company_name,contact_person:customer.contact_person||"",
            phone:customer.phone||"",email:customer.email||"",address:customer.address||"",
            city:customer.city||"",state:customer.state||"",
          }:current.newCustomer,
          projectId,
          projectName: project?.name || current.projectName,
          address: project?.address || current.address,
          city: project?.city || current.city,
          state: project?.state || current.state,
          buildingId: "",
          buildingName: projectId ? "" : current.buildingName,
        }));
      })
      .catch((e) => setMessage({ kind: "error", text: e.message }));
  }, [workspace]);
  useEffect(()=>{
    api<Product[]>(`/api/v1/products?workspace=${data.application}`)
      .then(setProducts)
      .catch(e=>setMessage({kind:"error",text:e.message}));
  },[data.application]);
  useEffect(() => {
    if (!data.projectId) {
      setBuildings([]);
      return;
    }
    api<ProjectBuilding[]>(`/api/v1/projects/${data.projectId}/buildings`)
      .then(setBuildings)
      .catch((e) => setMessage({ kind: "error", text: e.message }));
  }, [data.projectId]);
  const chooseProject = (projectId: string) => {
    const project = projects.find((p) => p.id === projectId);
    const customer=customers.find(item=>item.id===project?.customer_id);
    updateData((current) => ({
      ...current,
      projectId,
      buildingId: "",
      projectName: project?.name || "",
      customerId: project?.customer_id || current.customerId,
      customerDetailsDirty:false,
      newCustomer:customer?{
        company_name:customer.company_name,contact_person:customer.contact_person||"",
        phone:customer.phone||"",email:customer.email||"",address:customer.address||"",
        city:customer.city||"",state:customer.state||"",
      }:current.newCustomer,
      address: project?.address || "",
      city: project?.city || "",
      state: project?.state || "",
      buildingName: "",
    }));
  };
  const chooseBuilding = async (buildingId: string) => {
    if (!buildingId) {
      updateData((current) => ({
        ...current,
        buildingId: "",
        buildingName: "",
      }));
      return;
    }
    try {
      const detail = await api<BuildingDetail>(
        `/api/v1/projects/${data.projectId}/buildings/${buildingId}`,
      );
      updateData((current) => ({
        ...current,
        buildingId,
        buildingName: detail.building.name,
        floors: detail.floors.map((f) => ({
          id: f.id,
          key: f.id || key(),
          name: f.name,
          rooms: f.rooms.map((r) => ({
            id: r.id,
            key: r.id || key(),
            parent_room_id: r.parent_room_id || undefined,
            parent_key: r.parent_room_id || undefined,
            name: r.name,
            room_type: r.room_type || "",
            area: r.area || undefined,
            occupancy: r.occupancy || undefined,
            notes: r.notes || "",
            requirements: (r.requirements || []).map((item) => ({
              product_id: item.product.id,
              quantity: item.quantity,
              notes: item.notes || "",
            })),
          })),
        })),
      }));
    } catch (e: any) {
      setMessage({ kind: "error", text: e.message });
    }
  };
  useEffect(() => {
    const buildingId = search.get("building_id");
    if (
      buildingId &&
      data.projectId &&
      buildings.some((b) => b.id === buildingId) &&
      data.buildingId !== buildingId
    )
      chooseBuilding(buildingId);
  }, [buildings]);
  useEffect(() => {
    if (!id) return;
    api<Inquiry>(`/api/v1/inquiries/${id}`)
      .then((x) => {
        if (x.workspace.toLowerCase() !== workspace.toLowerCase())
          throw new Error("This inquiry belongs to another application.");
        const structure =
          x.structure?.find((b) => b.id === x.building_id) || x.structure?.[0];
        setNumber(x.number);
        setStep(Math.max(1, Math.min(5, x.wizard_step || 1)));
        setData({
          inquiryNumber: x.number,
          application: x.workspace,
          customerId: x.customer.id,
          customerDetailsDirty:false,
          newCustomer: {
            company_name: x.customer.company_name,
            contact_person: x.customer.contact_person || "",
            phone: x.customer.phone || "",
            email: x.customer.email || "",
            address: x.customer.address || "",
            city: x.customer.city || "",
            state: x.customer.state || "",
          },
          projectId: x.project.id,
          projectName: x.project.name,
          address: x.project.address || "",
          city: x.project.city || "",
          state: x.project.state || "",
          buildingId: structure?.id || "",
          buildingName: structure?.name || "",
          partnerEnabled: Boolean(x.partner),
          partner: x.partner || {
            business_name: "",
            mobile: "",
            email: "",
            address: "",
          },
          floors: (structure?.floors || []).map((f) => ({
            id: f.id,
            key: f.id || key(),
            name: f.name,
            rooms: f.rooms.map((r) => ({
              id: r.id,
              key: r.id || key(),
              parent_room_id: r.parent_room_id || undefined,
              parent_key: r.parent_room_id || undefined,
              name: r.name,
              room_type: r.room_type || "",
              area: r.area || undefined,
              occupancy: r.occupancy || undefined,
              notes: r.notes || "",
              requirements: r.requirements.map((q) => ({
                product_id: q.product.id,
                quantity: q.quantity,
                notes: q.notes || "",
              })),
            })),
          })),
          notes: x.notes || "",
          portalAccess: {
            enabled: false,
            contact_name: x.customer.contact_person || "",
            email: x.customer.email || "",
            phone: x.customer.phone || "",
            customer_role: "CUSTOMER",
            application_access: [x.workspace],
            send_invitation: true,
            invitation_message: "",
            building_id: undefined,
            confirm_existing_user: false,
          },
        });
        setDirty(false);
        setLoading(false);
      })
      .catch((e) => {
        setMessage({ kind: "error", text: e.message });
        setLoading(false);
      });
  }, [id, workspace]);
  const errors = useMemo(() => validateWizard(data), [data]);
  const stepValid = () =>
    step === 1
      ? errors.filter((x) => !x.includes("floor") && !x.includes("room"))
          .length === 0
      : step === 2
        ? errors.length === 0
        : step === 3
          ? aggregate(data).length > 0
          : true;
  const normalizedFloorsForSave = () => {
    const persistedRooms = new Set<string>();
    return data.floors.map((floor) => ({
      id: floor.id,
      name: floor.name.trim(),
      rooms: floor.rooms
        .filter((room) => {
          if (!room.id) return true;
          if (persistedRooms.has(room.id)) return false;
          persistedRooms.add(room.id);
          return true;
        })
        .map((room) => ({
          id: room.id,
          key: room.key,
          parent_room_id: room.parent_room_id,
          parent_key: room.parent_key,
          name: room.name.trim(),
          room_type: room.room_type?.trim() || undefined,
          area: room.area,
          occupancy: room.occupancy,
          notes: room.notes?.trim() || undefined,
          requirements: room.requirements.map((requirement) => ({
            ...requirement,
            notes: requirement.notes?.trim() || undefined,
          })),
        })),
    }));
  };
  const payload = (updating = false) => ({
    workspace: data.application,
    number: data.inquiryNumber.trim() || undefined,
    customer_id: data.customerId === "__new__" ? undefined : data.customerId,
    customer:
      data.customerId === "__new__"
        ? {
            company_name: data.newCustomer.company_name.trim(),
            contact_person: data.newCustomer.contact_person.trim() || undefined,
            phone: data.newCustomer.phone.trim(),
            email: data.newCustomer.email.trim(),
            address: data.newCustomer.address.trim() || undefined,
            city: data.newCustomer.city.trim() || data.city.trim(),
            state: data.newCustomer.state.trim() || data.state.trim(),
          }
        : undefined,
    project_id: data.projectId || undefined,
    building_id: data.buildingId || undefined,
    project_name: data.projectName.trim(),
    address: data.address.trim(),
    city: data.city.trim(),
    state: data.state.trim(),
    partner: data.partnerEnabled
      ? {
          business_name: data.partner.business_name.trim(),
          mobile: data.partner.mobile.trim(),
          email: data.partner.email.trim(),
          address: data.partner.address.trim(),
        }
      : undefined,
    ...(updating ? { remove_partner: !data.partnerEnabled } : {}),
    building_name: data.buildingName.trim(),
    floors_data: normalizedFloorsForSave(),
    wizard_step: step,
    notes: data.notes.trim() || undefined,
  });
  const accessResultRef=useRef<{activation_link?:string}>({});
  const saveInFlightRef=useRef(false);
  const [submittedId,setSubmittedId]=useState<string>();
  const [accessResult,setAccessResult]=useState<{warning?:string;activation_link?:string;smtp_accepted?:boolean}>();
  const portalInvitationPayload = (projectApplications: string[]) => {
    const allowedApplications = new Set(
      (projectApplications.length ? projectApplications : [data.application]).map(
        (value) => value.toUpperCase(),
      ),
    );
    const application_access = Array.from(
      new Set([
        data.application,
        ...data.portalAccess.application_access.map(
          (value) => value.toUpperCase() as "LIGHTING" | "AUTOMATION",
        ),
      ]),
    ).filter((value) => allowedApplications.has(value));
    return {
      ...data.portalAccess,
      application_access,
      building_id: data.portalAccess.building_id || null,
    };
  };
  const save = async (show = true) => {
    if (saveInFlightRef.current) return null;
    if (errors.length) {
      setMessage({ kind: "error", text: errors[0] });
      return null;
    }
    if (!draftId && (!data.projectId || !data.buildingId)) {
      const creating = [
        !data.projectId ? `new project “${data.projectName}”` : null,
        !data.buildingId ? `new building “${data.buildingName}”` : null,
      ]
        .filter(Boolean)
        .join(" and ");
      if (!window.confirm(`This will create a ${creating}. Continue?`))
        return null;
    }
    saveInFlightRef.current = true;
    setBusy(true);
    try {
      if(data.customerId!=="__new__"&&data.customerId&&data.customerDetailsDirty){
        const updatedCustomer=await patch<Customer>(`/api/v1/customers/${data.customerId}`,{
          company_name:data.newCustomer.company_name.trim(),
          contact_person:data.newCustomer.contact_person.trim()||null,
          phone:data.newCustomer.phone.trim()||null,
          email:data.newCustomer.email.trim()||null,
          address:data.newCustomer.address.trim()||null,
          city:data.newCustomer.city.trim()||null,
          state:data.newCustomer.state.trim()||null,
        });
        setCustomers(current=>current.map(item=>item.id===updatedCustomer.id?updatedCustomer:item));
      }
      let x: Inquiry;
      if (draftId)
        x = await patch<Inquiry>(`/api/v1/inquiries/${draftId}`, payload(true));
      else {
        x = await post<Inquiry>("/api/v1/inquiries", payload(false));
        setDraftId(x.id);
        setNumber(x.number);
      }
      setNumber(x.number);
      setData(current=>({...current,inquiryNumber:x.number,application:x.workspace,customerDetailsDirty:false}));
      if (data.portalAccess.enabled && !invitationCreated) {
        const invite = await post<any>(
          `/api/v1/inquiries/${x.id}/customer-invitations`,
          portalInvitationPayload(x.project.workspaces || [x.workspace]),
        );
        setInvitationCreated(true);
        setAccessResult(invite);accessResultRef.current=invite;
        if (invite.warning)
          setMessage({
            kind: "warning",
            text: `${invite.warning}`,
          });
      } else if (show)
        setMessage({ kind: "success", text: `Draft ${x.number} saved.` });
      setDirty(false);
      return x;
    } catch (e: any) {
      setMessage({ kind: "error", text: e.message });
      return null;
    } finally {
      saveInFlightRef.current = false;
      setBusy(false);
    }
  };
  const next = () => {
    if (!stepValid()) {
      setMessage({
        kind: "error",
        text:
          step === 3
            ? "Add at least one product before continuing."
            : errors[0] || "Complete the required fields.",
      });
      return;
    }
    setMessage(undefined);
    setStep((s) => Math.min(5, s + 1));
  };
  const submit = async () => {
    if (errors.length || aggregate(data).length === 0) {
      setMessage({
        kind: "error",
        text: errors[0] || "Add at least one product before submission.",
      });
      return;
    }
    const x = await save(false);
    if (!x) return;
    setBusy(true);
    try {
      await post(`/api/v1/inquiries/${x.id}/submit`);
      const destination=x.workspace.toLowerCase();
      if(accessResultRef.current.activation_link){setMessage({kind:"warning",text:"Inquiry submitted. Save the manual setup link above before opening the inquiry."});setSubmittedId(x.id)}else nav(`/app/${destination}/inquiries/${x.id}`);
    } catch (e: any) {
      setMessage({ kind: "error", text: e.message });
    } finally {
      setBusy(false);
    }
  };
  if (loading) return <div className="loading">Loading inquiry...</div>;
  return (
    <div className="inquiry-wizard-page">
      <PageTitle
        title={id ? "Edit Inquiry" : "Create Inquiry"}
        subtitle="Build the project scope, room requirements and bill of quantities"
        badge="Admin"
      />
      <InquiryWizardStepper step={step} onStep={setStep} />
      {accessResult&&<AccessDispatch result={accessResult}/>}
      {submittedId&&<Button onClick={()=>nav(`/app/${data.application.toLowerCase()}/inquiries/${submittedId}`)}>Open submitted inquiry</Button>}
      {message && <Notice kind={message.kind}>{message.text}</Notice>}
      <main className="wizard-stage">
        {step === 1 && (
          <StepProjectClient
            data={data}
            setData={updateData}
            customers={customers}
            projects={projects}
            buildings={buildings}
            onProject={chooseProject}
            onBuilding={chooseBuilding}
            inquiryNumber={number}
          />
        )}{" "}
        {step === 2 && (
          <StepProjectStructure data={data} setData={updateData} />
        )}{" "}
        {step === 3 && (
          <StepRoomProducts
            data={data}
            setData={updateData}
            products={products}
          />
        )}{" "}
        {step === 4 && <StepBOQ data={data} products={products} />}{" "}
        {step === 5 && (
          <StepReview
            data={data}
            customers={customers}
            products={products}
            inquiryNumber={number}
          />
        )}
      </main>
      <div className="sticky-actions">
        <div>
          {step === 1 ? (
            <Button
              variant="secondary"
              onClick={() =>
                (!dirty ||
                  window.confirm("Discard unsaved inquiry changes?")) &&
                nav(-1)
              }
            >
              Cancel
            </Button>
          ) : (
            <Button
              variant="secondary"
              onClick={() => setStep((s) => Math.max(1, s - 1))}
            >
              <ChevronLeft size={16} /> Back
            </Button>
          )}
        </div>
        <div>
          <span className="action-step-label">Step {step} of 5</span>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => save(true)}
          >
            <Save size={16} /> {busy ? "Saving..." : "Save Draft"}
          </Button>
          {step < 5 ? (
            <Button onClick={next}>
              Continue <ChevronRight size={16} />
            </Button>
          ) : (
            <Button onClick={submit} disabled={busy}>
              {busy ? "Submitting..." : "Create / Submit Inquiry"}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
