import {useParams,useSearchParams} from 'react-router-dom'
import ModelCataloguePage from './ModelCataloguePage'
import ProductDetailPage from './ProductDetailPage'

export default function FamilyCatalogueRoute(){
  const {id=''}=useParams(),[search]=useSearchParams()
  return search.get('view')==='models'?<ModelCataloguePage familyId={id}/>:<ProductDetailPage/>
}
