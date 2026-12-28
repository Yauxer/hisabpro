import {useEffect,useState} from 'react'
import {personnelAPI} from '../services/api.js'
import s from '../pages/Personnel.module.css'

const CLE='hisabpro.documents-rh.signataire'
function signataireMemorise(){try{return JSON.parse(localStorage.getItem(CLE))||{}}catch{return {}}}

function telecharger({blob,filename}){
  const url=URL.createObjectURL(blob),lien=document.createElement('a');lien.href=url;lien.download=filename;lien.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}

// Lot 986 : attestations, certificat et contrat, depuis les seules données approuvées.
export default function PersonnelDocuments({dossier:d,droits,ui,aujourdHui}){
  const {Erreur}=ui,[etat,setEtat]=useState({data:null,erreur:''}),[choix,setChoix]=useState(null)
  const autorise=droits.ecriture&&droits.cap('proposer')&&droits.cap('lire_identifiants_sensibles')
  useEffect(()=>{if(!autorise)return;let vivant=true;setEtat({data:null,erreur:''})
    personnelAPI.documentsRH(d.employe_id).then(data=>{if(vivant)setEtat({data,erreur:''})}).catch(e=>{if(vivant)setEtat({data:null,erreur:e.message})})
    return()=>{vivant=false}},[d.employe_id,d.revision,autorise])
  if(!autorise)return null
  return <section className={s.carte} aria-label="Documents à imprimer"><h2>Documents à imprimer</h2><Erreur message={etat.erreur}/>
    {!etat.data&&!etat.erreur&&<p role="status">Chargement des documents…</p>}
    {etat.data&&<ul className={s.documents}>{etat.data.documents.map(x=><li key={x.type}><div><strong>{x.titre}</strong>{x.blocage&&<small>{x.blocage}</small>}</div>
      <button className={s.secondaire} disabled={!!x.blocage} aria-label={`Préparer : ${x.titre}`} onClick={()=>setChoix(x)}>Préparer</button></li>)}</ul>}
    <p className={s.discret}>Les documents reprennent les informations approuvées du dossier. Relisez-les avant signature. Une fois signés, ils peuvent être déposés dans les pièces privées.</p>
    {choix&&<Preparation type={choix.type} titre={choix.titre} options={etat.data} eid={d.employe_id} ui={ui} aujourdHui={aujourdHui} onFermer={()=>setChoix(null)}/>}
  </section>
}

function Preparation({type,titre,options,eid,ui,aujourdHui,onFermer}){
  const {Champ,Formulaire}=ui,memo=signataireMemorise()
  const [v,setV]=useState({signataire:memo.signataire||'',qualite:memo.qualite||'',lieu:options.lieu||'',date_document:aujourdHui(),periode_debut:'',periode_fin:'',inclure_net:false,libre_engagement:false})
  const [postes,setPostes]=useState(options.postes),[articles,setArticles]=useState(options.articles)
  const champ=(k,label,props={})=><Champ label={label}><input required {...props} value={v[k]} onChange={e=>setV(p=>({...p,[k]:e.target.value}))}/></Champ>
  const coche=(k,label)=><label className={s.coche}><input type="checkbox" checked={v[k]} onChange={e=>setV(p=>({...p,[k]:e.target.checked}))}/>{label}</label>
  const modifier=(set,i,k,x)=>set(l=>l.map((a,j)=>j===i?{...a,[k]:x}:a)),retirer=(set,i)=>set(l=>l.filter((_,j)=>j!==i))
  return <Formulaire titre={titre} libelle="Télécharger le PDF" onFermer={onFermer} onEnvoyer={async()=>{
    const {signataire,qualite,lieu,date_document}=v,data={signataire,qualite,lieu,date_document}
    if(type==='attestation_presence')Object.assign(data,{periode_debut:v.periode_debut,periode_fin:v.periode_fin})
    if(type==='attestation_salaire')data.inclure_net=v.inclure_net
    if(type==='certificat_travail')Object.assign(data,{postes,libre_engagement:v.libre_engagement})
    if(type==='contrat')data.articles=articles
    telecharger(await personnelAPI.genererDocumentRH(eid,type,data))
    try{localStorage.setItem(CLE,JSON.stringify({signataire,qualite}))}catch{/* stockage indisponible */}
    onFermer()
  }}>
    <div className={s.grille}>{champ('signataire','Signataire',{maxLength:150,placeholder:'Nom et prénom'})}{champ('qualite','Qualité du signataire',{maxLength:120,placeholder:'Gérant, directeur…'})}
      {champ('lieu','Fait à',{maxLength:100})}{champ('date_document','Date du document',{type:'date'})}
      {type==='attestation_presence'&&<>{champ('periode_debut','Présence du',{type:'date'})}{champ('periode_fin','Présence au',{type:'date'})}</>}</div>
    {type==='attestation_salaire'&&(options.net_disponible?coche('inclure_net',`Indiquer aussi le salaire net du dernier bulletin validé (${options.net_disponible})`)
      :<p className={s.discret}>Aucun bulletin validé : seul le salaire brut sera indiqué.</p>)}
    {type==='certificat_travail'&&<><h3>Postes occupés</h3>{postes.map((p,i)=><div className={s.grille} key={i}>
      <Champ label={`Poste ${i+1}`}><input required maxLength={150} value={p.poste} onChange={e=>modifier(setPostes,i,'poste',e.target.value)}/></Champ>
      <Champ label={`Poste ${i+1} : du`}><input required type="date" value={p.du||''} onChange={e=>modifier(setPostes,i,'du',e.target.value)}/></Champ>
      <Champ label={`Poste ${i+1} : au`}><input required type="date" value={p.au||''} onChange={e=>modifier(setPostes,i,'au',e.target.value)}/></Champ>
      {postes.length>1&&<button type="button" className={s.secondaire} onClick={()=>retirer(setPostes,i)}>Retirer le poste {i+1}</button>}</div>)}
      <button type="button" className={s.secondaire} onClick={()=>setPostes(l=>[...l,{poste:'',du:'',au:''}])}>Ajouter un poste</button>
      {coche('libre_engagement','Ajouter « libre de tout engagement »')}
      <p className={s.discret}>Le certificat indique seulement les dates d’entrée et de sortie et les postes occupés (article 72 du Code du travail). Il se remet dans les huit jours suivant la fin du contrat.</p></>}
    {type==='solde_tout_compte'&&<p className={s.discret}>Le reçu reprend le bulletin du mois de sortie. Imprimez-le en deux exemplaires : le salarié écrit « lu et approuvé » et signe. S’il ne sait pas lire, l’inspecteur du travail doit aussi signer. Le reçu peut être dénoncé pendant 60 jours (articles 73 à 76 du Code du travail).</p>}
    {type==='contrat'&&<><p className={s.notice}>Modèle à adapter. Remplacez chaque passage « [À COMPLÉTER…] » et faites relire le contrat avant signature.</p>
      {articles.map((a,i)=><div className={s.article} key={i}><Champ label={`Titre de l’article ${i+1}`}><input required maxLength={150} value={a.titre} onChange={e=>modifier(setArticles,i,'titre',e.target.value)}/></Champ>
        <Champ label={`Texte de l’article ${i+1}`}><textarea required maxLength={4000} value={a.texte} onChange={e=>modifier(setArticles,i,'texte',e.target.value)}/></Champ>
        <button type="button" className={s.secondaire} onClick={()=>retirer(setArticles,i)}>Retirer l’article {i+1}</button></div>)}
      <button type="button" className={s.secondaire} onClick={()=>setArticles(l=>[...l,{titre:'',texte:''}])}>Ajouter un article</button></>}
  </Formulaire>
}
