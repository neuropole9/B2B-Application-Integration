// @vitest-environment jsdom
import {cleanup,render,screen,waitFor} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {afterEach,expect,it,vi} from 'vitest'
import {MemoryRouter,Route,Routes} from 'react-router-dom'
import ProductsPage from './ProductsPage'
const mocks=vi.hoisted(()=>({api:vi.fn(),post:vi.fn()}))
vi.mock('../api/client',()=>mocks)
vi.mock('../app/AuthContext',()=>({useAuth:()=>({user:{role:'SUPER_ADMIN'}})}))
afterEach(()=>{cleanup();vi.clearAllMocks()})
it('retries the first variant without creating another family or losing the draft',async()=>{
  mocks.api.mockImplementation((path:string)=>Promise.resolve(path.includes('/categories')?
    [{id:'category',name:'Test category',count:0}]:{items:[],page:1,page_size:24,total:0,pages:1,brands:[]}))
  let variants=0
  mocks.post.mockImplementation((path:string)=>{
    if(path==='/api/v1/product-families')return Promise.resolve({id:'saved-family'})
    if(path.includes('/variants'))return ++variants===1?Promise.reject(new Error('SKU already exists')):Promise.resolve({id:'variant'})
    throw new Error('Unexpected request '+path)
  })
  render(<MemoryRouter initialEntries={['/app/lighting/products']}><Routes>
    <Route path='/app/:workspace/products' element={<ProductsPage/>}/>
    <Route path='/app/:workspace/products/:id' element={<div>Family detail opened</div>}/>
  </Routes></MemoryRouter>)
  const user=userEvent.setup()
  await waitFor(()=>expect(mocks.api).toHaveBeenCalled())
  await user.click(screen.getByRole('button',{name:'New Product Family'}))
  await user.type(screen.getByLabelText('Family name *'),'Audit family')
  await user.selectOptions(screen.getByLabelText('Category *'),'category')
  await user.type(screen.getByLabelText('SKU'),'DUPLICATE')
  await user.click(screen.getByRole('button',{name:'Create Family'}))
  await screen.findByText(/The family was saved/)
  expect((screen.getByLabelText('Family name *') as HTMLInputElement).value).toBe('Audit family')
  await user.clear(screen.getByLabelText('SKU'));await user.type(screen.getByLabelText('SKU'),'UNIQUE')
  await user.click(screen.getByRole('button',{name:'Save First Variant'}))
  await screen.findByText('Family detail opened')
  expect(mocks.post.mock.calls.filter(([path])=>path==='/api/v1/product-families')).toHaveLength(1)
  expect(mocks.post.mock.calls.filter(([path])=>path==='/api/v1/product-families/saved-family/variants')).toHaveLength(2)
})
