// @vitest-environment jsdom
import {cleanup,render,screen} from '@testing-library/react'
import {afterEach,expect,it,vi} from 'vitest'
import {MemoryRouter,Route,Routes,useLocation,useParams} from 'react-router-dom'
import FamilyCatalogueRoute from './FamilyCatalogueRoute'
import ProductModelRoute from './ProductModelRoute'

const mocks=vi.hoisted(()=>({api:vi.fn()}))
vi.mock('../api/client',()=>mocks)
vi.mock('./ProductDetailPage',()=>({default:()=> <div>Restored product editor</div>}))
vi.mock('./ModelCataloguePage',()=>({default:()=> <div>Optional model catalogue</div>}))
vi.mock('./ProductModelPage',()=>({default:()=> <div>Optional model workspace</div>}))
afterEach(()=>{cleanup();vi.clearAllMocks()})

function Destination(){
  const location=useLocation(),{id}=useParams()
  return <div>{id}{location.search}</div>
}
function renderRoute(path:string){
  return render(<MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/app/:workspace/products/:id" element={<FamilyCatalogueRoute/>}/>
    <Route path="/app/:workspace/product-models/:id" element={<ProductModelRoute/>}/>
  </Routes></MemoryRouter>)
}
it('opens the previous product editor directly for a family',()=>{
  renderRoute('/app/lighting/products/family')
  expect(screen.getByText('Restored product editor')).toBeTruthy()
})
it('keeps the selected SKU in the previous product editor',()=>{
  renderRoute('/app/lighting/products/family?model=sku')
  expect(screen.getByText('Restored product editor')).toBeTruthy()
})
it('keeps the model catalogue as an explicit optional family view',()=>{
  renderRoute('/app/lighting/products/family?view=models')
  expect(screen.getByText('Optional model catalogue')).toBeTruthy()
})
it('opens model tools only when explicitly requested',()=>{
  renderRoute('/app/lighting/product-models/model?advanced=1')
  expect(screen.getByText('Optional model workspace')).toBeTruthy()
  expect(mocks.api).not.toHaveBeenCalled()
})
it('redirects an existing model bookmark to its family and exact SKU',async()=>{
  mocks.api.mockResolvedValue({family_id:'family',variants:[{id:'sku'}]})
  render(<MemoryRouter initialEntries={['/app/automation/product-models/model']}><Routes>
    <Route path="/app/:workspace/product-models/:id" element={<ProductModelRoute/>}/>
    <Route path="/app/:workspace/products/:id" element={<Destination/>}/>
  </Routes></MemoryRouter>)
  expect(await screen.findByText('family?model=sku')).toBeTruthy()
  expect(mocks.api).toHaveBeenCalledWith('/api/v1/product-models/model')
})
it('opens a model without SKUs at the family editor where a variant can be added',async()=>{
  mocks.api.mockResolvedValue({family_id:'family',variants:[]})
  render(<MemoryRouter initialEntries={['/app/lighting/product-models/model']}><Routes>
    <Route path="/app/:workspace/product-models/:id" element={<ProductModelRoute/>}/>
    <Route path="/app/:workspace/products/:id" element={<Destination/>}/>
  </Routes></MemoryRouter>)
  expect(await screen.findByText('family')).toBeTruthy()
})
