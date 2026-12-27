import {useEffect,useId,useRef,useState} from 'react'
import {Link} from 'react-router-dom'
import {personnelAPI as api} from '../services/api.js'
import EtatVide from './EtatVide.jsx'
import {Champ,Erreur,Formulaire} from './PaieVariables.jsx'
import {pluriel} from '../utils/formatPaie.js'
import s from '../pages/Personnel.module.css'

const initiales=nom=>nom.trim().split(/\s+/).filter(m=>/^\p{L}/u.test(m)).slice(0,2).map(m=>m[0].toUpperCase()).join('')||'?'

export function Portrait({nom,photo,grand}){
  const classe=`${s.portrait} ${grand?s.grand:''}`
  return photo?<img className={classe} src={photo} alt={grand?`Photo de ${nom}`:''}/>:<span className={classe} aria-hidden="true">{initiales(nom)}</span>
}

export function PhotoFiche({dossier:d,droits}){
  const id=useId(),champ=useRef(null),[photo,setPhoto]=useState(d.photo),[occupe,setOccupe]=useState(false),[erreur,setErreur]=useState('')
  const peut=droits.ecriture&&droits.cap('proposer')
  async function faire(action){if(occupe)return;setOccupe(true);setErreur('');try{setPhoto((await action()).photo)}catch(e){setErreur(e.message)}finally{setOccupe(false)}}
  return <div className={s.photo}><Portrait nom={d.nom} photo={photo} grand/>
    {peut&&<div className={s.actionsPhoto}>{d.statut!=='SORTI'&&<><button type="button" className={s.lienBouton} disabled={occupe} onClick={()=>champ.current.click()}>{occupe?'Envoi…':photo?'Changer la photo':'Ajouter une photo'}</button>
      <input ref={champ} id={id} hidden type="file" accept="image/jpeg,image/png" aria-label="Photo du salarié" onChange={e=>{const f=e.target.files?.[0];e.target.value='';if(!f)return
        if(f.size>10485760){setErreur('Choisissez une photo de 10 Mo au maximum.');return}faire(()=>api.deposerPhoto(d.employe_id,f))}}/></>}
      {photo&&<button type="button" className={s.lienBouton} disabled={occupe} onClick={()=>{if(window.confirm(`Supprimer la photo de ${d.nom} ?`))faire(()=>api.supprimerPhoto(d.employe_id))}}>Supprimer la photo</button>}</div>}
    <Erreur message={erreur}/></div>
}

export default function PersonnelOrganigramme({droits,base}){
  const [etat,setEtat]=useState({data:null,erreur:''}),[revision,setRevision]=useState(0),[choix,setChoix]=useState(null)
  useEffect(()=>{let vivant=true;api.organigramme().then(data=>{if(vivant)setEtat({data,erreur:''})}).catch(e=>{if(vivant)setEtat({data:null,erreur:e.message})});return()=>{vivant=false}},[revision])
  const {data,erreur}=etat,peut=droits.ecriture&&droits.cap('proposer')
  if(!data)return <><Erreur message={erreur}/>{!erreur&&<p role="status">Chargement de l’organigramme…</p>}</>
  const tous=data.salaries,equipe=id=>tous.filter(x=>x.responsable_id===id),partis=tous.filter(x=>x.responsable_parti)
  if(!tous.length)return <section className={s.carte}><EtatVide icone="ti-sitemap" titre="Aucun salarié en poste">L’organigramme se construit avec les salariés dont le dossier est approuvé.</EtatVide></section>
  const Branche=({x})=>{const sous=equipe(x.employe_id);return <li><div className={s.case}><Portrait nom={x.nom} photo={x.photo}/><div><Link className={s.nomCase} to={`${base}/${x.employe_id}`}>{x.nom}</Link>
      <small>{x.poste||'Poste non renseigné'}</small>{x.service&&<small>{x.service}</small>}
      {peut&&<button type="button" className={s.lienBouton} aria-label={`Choisir le responsable de ${x.nom}`} onClick={()=>setChoix(x)}>{x.responsable_id?'Changer de responsable':'Choisir le responsable'}</button>}</div></div>
    {sous.length>0&&<ul className={sous.every(y=>!equipe(y.employe_id).length)?s.pile:undefined}>{sous.map(y=><Branche key={y.employe_id} x={y}/>)}</ul>}</li>}
  return <>{partis.length>0&&<p role="alert" className={s.notice}>Responsable sorti de l’entreprise : {partis.map(x=>`${x.responsable_parti} (pour ${x.nom})`).join(', ')}. Choisissez un nouveau responsable.</p>}
    <section className={s.carte} aria-label="Organigramme"><div className={s.titreFiche}><div><h2>Organigramme</h2><p>{pluriel(tous.length,'salarié')} en poste. Les personnes sans responsable sont placées sous la société.</p></div></div>
      <div className={s.organigramme}><ul><li><div className={`${s.case} ${s.racine}`}><i className="ti ti-building" aria-hidden="true"/><strong>{data.societe}</strong></div>
        <ul className={equipe(null).every(y=>!equipe(y.employe_id).length)?s.pile:undefined}>{equipe(null).map(x=><Branche key={x.employe_id} x={x}/>)}</ul></li></ul></div></section>
    {choix&&<Responsable x={choix} tous={tous} onFermer={()=>setChoix(null)} onFini={()=>{setChoix(null);setRevision(v=>v+1)}}/>}</>
}

function Responsable({x,tous,onFermer,onFini}){
  const [v,setV]=useState(x.responsable_id??'')
  const dependants=new Set([x.employe_id]);for(let n=0;n!==dependants.size;){n=dependants.size;tous.forEach(y=>{if(dependants.has(y.responsable_id))dependants.add(y.employe_id)})}
  return <Formulaire titre={`Responsable de ${x.nom}`} libelle="Enregistrer" onFermer={onFermer} onEnvoyer={async()=>{await api.rattacher({employe_id:x.employe_id,responsable_id:v===''?null:Number(v)});onFini()}}>
    <Champ label="Responsable direct"><select value={v} onChange={e=>setV(e.target.value)}><option value="">Aucun : directement sous la société</option>
      {tous.filter(y=>!dependants.has(y.employe_id)).map(y=><option key={y.employe_id} value={y.employe_id}>{y.nom}{y.poste?` · ${y.poste}`:''}</option>)}</select></Champ>
    {dependants.size>1&&<p className={s.discret}>Son équipe le suit. Les personnes de cette équipe ne sont pas proposées.</p>}</Formulaire>
}
