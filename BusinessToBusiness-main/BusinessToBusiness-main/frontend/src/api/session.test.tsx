// @vitest-environment jsdom
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {cleanup,render,screen,waitFor} from '@testing-library/react'
import {raw,resetSessionState} from './client'
import {AuthenticatedImage} from '../components/AuthenticatedImage'
afterEach(()=>{cleanup();vi.unstubAllGlobals();document.cookie='csrf_token=; max-age=0'})
beforeEach(()=>{resetSessionState();document.cookie='csrf_token=test'})
it('refreshes once for concurrent 401s with one retry per request',async()=>{const counts=new Map<string,number>();vi.stubGlobal('fetch',vi.fn(async(input:string)=>{const n=counts.get(input)||0;counts.set(input,n+1);return new Response('',{status:input.includes('/refresh')||n?200:401})}));const result=await Promise.all([raw('/api/v1/one'),raw('/api/v1/two')]);expect(result.every(x=>x.ok)).toBe(true);expect(counts.get('/api/v1/auth/refresh')).toBe(1);expect(counts.get('/api/v1/one')).toBe(2);expect(counts.get('/api/v1/two')).toBe(2)})
it('emits one terminal sign-in event and stops refreshing after rejection',async()=>{const expired=vi.fn();window.addEventListener('auth-expired',expired);const fetch=vi.fn(async()=>new Response('',{status:401}));vi.stubGlobal('fetch',fetch);await raw('/api/v1/protected');await raw('/api/v1/another');expect(fetch.mock.calls.length).toBe(3);expect(expired).toHaveBeenCalledOnce();window.removeEventListener('auth-expired',expired)})
it.each([403,404])('does not refresh or log out for %s',async status=>{const expired=vi.fn();window.addEventListener('auth-expired',expired);const fetch=vi.fn(async()=>new Response('',{status}));vi.stubGlobal('fetch',fetch);await raw('/api/v1/protected');expect(fetch).toHaveBeenCalledOnce();expect(expired).not.toHaveBeenCalled();window.removeEventListener('auth-expired',expired)})
it('makes one initial signed-out auth/me request',async()=>{document.cookie='csrf_token=; max-age=0';const fetch=vi.fn(async()=>new Response('',{status:401}));vi.stubGlobal('fetch',fetch);await raw('/api/v1/auth/me');expect(fetch).toHaveBeenCalledOnce()})
it('deduplicates image bytes and revokes the object URL after cleanup',async()=>{const fetch=vi.fn(async()=>new Response(new Blob(['image']),{status:200}));vi.stubGlobal('fetch',fetch);const create=vi.fn(()=> 'blob:private-image'),revoke=vi.fn();vi.stubGlobal('URL',{createObjectURL:create,revokeObjectURL:revoke});const result=render(<><AuthenticatedImage src="/api/v1/product-media/test/file" alt="One"/><AuthenticatedImage src="/api/v1/product-media/test/file" alt="Two"/></>);await screen.findByAltText('One');expect(fetch).toHaveBeenCalledOnce();expect(create).toHaveBeenCalledOnce();result.unmount();expect(revoke).toHaveBeenCalledWith('blob:private-image')})
it('keeps a stable missing-image fallback without retries',async()=>{const fetch=vi.fn(async()=>new Response('',{status:404}));vi.stubGlobal('fetch',fetch);const result=render(<AuthenticatedImage src="/api/v1/product-media/missing/file" alt="Missing"/>);await screen.findByRole('img',{name:'Image unavailable: Missing'});result.rerender(<AuthenticatedImage src="/api/v1/product-media/missing/file" alt="Missing"/>);await waitFor(()=>expect(fetch).toHaveBeenCalledOnce())})
it('refreshes an expired image once through the shared wrapper',async()=>{const counts=new Map<string,number>();vi.stubGlobal('fetch',vi.fn(async(input:string)=>{const n=counts.get(input)||0;counts.set(input,n+1);return new Response(n?'image':'',{status:input.includes('/refresh')||n?200:401})}));const OriginalURL=globalThis.URL;vi.stubGlobal('URL',class extends OriginalURL{static createObjectURL(){return 'blob:image'}static revokeObjectURL(){}});render(<AuthenticatedImage src="/api/v1/product-media/expired/file" alt="Refreshed"/>);await screen.findByAltText('Refreshed');expect(counts.get('/api/v1/auth/refresh')).toBe(1);expect(counts.get('/api/v1/product-media/expired/file')).toBe(2)})
it.each([503,'network'])('retains authentication when refresh fails transiently: %s',async failure=>{
 const expired=vi.fn();window.addEventListener('auth-expired',expired)
 vi.stubGlobal('fetch',vi.fn(async(input:string)=>{
  if(input.includes('/refresh')){if(failure==='network')throw new TypeError('Network unavailable');return new Response('',{status:503})}
  return new Response('',{status:401})
 }))
 const response=await raw('/api/v1/protected');expect(response.status).toBe(503);expect(expired).not.toHaveBeenCalled()
 window.removeEventListener('auth-expired',expired)
})
it('clears image bytes after permission removal without refetch loops',async()=>{
 const fetch=vi.fn(async(input:string)=>new Response(input.includes('denied')?'':'image',{status:input.includes('denied')?403:200}));vi.stubGlobal('fetch',fetch)
 const revoke=vi.fn();vi.stubGlobal('URL',{createObjectURL:()=> 'blob:private',revokeObjectURL:revoke})
 render(<AuthenticatedImage src="/api/v1/product-media/authorized/file" alt="Private"/>);await screen.findByAltText('Private')
 await raw('/api/v1/projects/denied')
 await screen.findByRole('img',{name:'Image unavailable: Private'});expect(revoke).toHaveBeenCalledWith('blob:private')
 expect(fetch).toHaveBeenCalledTimes(2)
})
