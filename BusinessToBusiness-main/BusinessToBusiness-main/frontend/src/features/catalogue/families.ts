import {api} from '../../api/client'

type Family={id:string;name:string;category_id:string}
export async function familyChoices(workspace:string):Promise<{items:Family[]}>{
  const items:Family[]=[]
  let pages=1
  for(let page=1;page<=pages;page++){
    const result=await api<{items:Family[];pages?:number}>(`/api/v1/product-families?workspace=${workspace}&page_size=100&page=${page}`)
    items.push(...result.items);pages=result.pages??1
  }
  return {items}
}
