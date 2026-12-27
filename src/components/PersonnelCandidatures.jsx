import {useEffect,useState} from 'react'
import {useNavigate} from 'react-router-dom'
import {personnelAPI as api} from '../services/api.js'
import EtatVide from './EtatVide.jsx'
import {Champ,Erreur,Formulaire} from './PaieVariables.jsx'
import {pluriel} from '../utils/formatPaie.js'
import s from '../pages/Personnel.module.css'

const ETATS={RECUE:'Reçue',ENTRETIEN:'Entretien',RETENUE:'Retenue',REFUSEE:'Refusée',EMBAUCHEE:'Embauchée'}
const PIECES={cv:'CV',lettre:'Lettre de motivation',diplome:'Diplôme ou attestation',autre:'Autre'}
const ETUDES=['Sans diplôme','Baccalauréat','Bac + 2','Bac + 3','Bac + 5','Doctorat']
const FICHE=['nom','poste','email','telephone','adresse','niveau_etudes','formation','experience','note']
const jour=v=>v?String(v).slice(0,10).split('-').reverse().join('/'):'—'
const plusDeuxAns=d=>{const [a,m,j]=d.split('-');return `${Number(a)+2}-${m}-${m==='02'&&j==='29'?'28':j}`}

export default function PersonnelCandidatures({droits,aujourdHui,Creation,base}){
  const autorise=droits.cap('lire_identifiants_sensibles'),peut=droits.ecriture&&droits.cap('proposer'),navigate=useNavigate()
  const [filtre,setFiltre]=useState({statut:'',recherche:'',decalage:0}),[texte,setTexte]=useState(''),[revision,setRevision]=useState(0),[ouverte,setOuverte]=useState(null),[form,setForm]=useState(null)
  const [etat,setEtat]=useState({data:null,erreur:''}),recharger=()=>setRevision(v=>v+1)
  useEffect(()=>{if(!autorise)return;let vivant=true
    api.candidatures(Object.fromEntries(Object.entries(filtre).filter(([,v])=>v!==''))).then(data=>{if(vivant)setEtat({data,erreur:''})}).catch(e=>{if(vivant)setEtat({data:null,erreur:e.message})})
    return()=>{vivant=false}},[autorise,filtre,revision])
  if(!autorise)return <div role="alert" className={s.notice}>Les candidatures contiennent des données personnelles : l’habilitation « Consulter les identifiants sensibles » est nécessaire.</div>
  const {data,erreur}=etat,libre=!filtre.statut&&!filtre.recherche
  if(ouverte)return <><Candidat id={ouverte} revision={revision} peut={peut} onRetour={()=>{setOuverte(null);recharger()}} onModifier={c=>setForm({type:'fiche',c})} onEmbaucher={c=>setForm({type:'embauche',c})} onSalarie={id=>navigate(`${base}/${id}`)}/>
    {form?.type==='fiche'&&<Saisie c={form.c} aujourdHui={aujourdHui} onFermer={()=>setForm(null)} onFini={()=>{setForm(null);recharger()}}/>}
    {form?.type==='embauche'&&<Creation droits={droits} initial={{nom:form.c.nom,poste:form.c.poste,email:form.c.email||'',telephone:form.c.telephone||'',adresse:form.c.adresse||'',motif:`Embauche après candidature n° ${form.c.id}`}}
      creer={v=>api.embaucherCandidat(form.c.id,{...v,revision:form.c.revision})} onFermer={()=>setForm(null)} onSucces={async r=>{await droits.recharger();navigate(`${base}/${r.employe_id}`)}}/>}</>
  return <>{data?.a_supprimer>0&&<p role="alert" className={s.notice}>{pluriel(data.a_supprimer,'candidature')} à supprimer : la date de conservation prévue est passée.</p>}
    <Erreur message={erreur}/>{!data&&!erreur&&<p role="status">Chargement des candidatures…</p>}
    {data&&<><div className={s.barre}><form className={s.recherche} onSubmit={e=>{e.preventDefault();setFiltre(f=>({...f,recherche:texte.trim(),decalage:0}))}}>
        <Champ label="Rechercher un candidat"><input value={texte} maxLength={150} placeholder="Nom ou poste" onChange={e=>setTexte(e.target.value)}/></Champ><button className={s.secondaire}>Rechercher</button></form>
        <Champ label="Statut"><select value={filtre.statut} onChange={e=>setFiltre(f=>({...f,statut:e.target.value,decalage:0}))}><option value="">Tous</option>{Object.entries(ETATS).map(([k,t])=><option key={k} value={k}>{t}</option>)}</select></Champ>
        {peut&&<div className={s.actions}><button className={s.primaire} onClick={()=>setForm({type:'fiche'})}>Ajouter une candidature</button></div>}</div>
      <section className={s.carte} aria-label="Candidatures">{!data.total?libre?<EtatVide icone="ti-user-search" titre="Aucune candidature">Notez ici les candidats, leur formation, leur expérience et le poste demandé.</EtatVide>:<p className={s.vide}>Aucune candidature ne correspond à cette recherche.</p>
        :<div className={s.tableau}><table aria-label="Liste des candidatures"><thead><tr><th>Candidat</th><th>Poste demandé</th><th>Études</th><th>Reçue le</th><th>Statut</th><th>Dossier</th></tr></thead><tbody>
          {data.elements.map(c=><tr key={c.id}><td><strong>{c.nom}</strong><small>{c.telephone||c.email||'Contact non renseigné'}</small></td><td>{c.poste}</td><td>{c.niveau_etudes||'—'}</td><td>{jour(c.date_candidature)}{c.a_supprimer&&<small>À supprimer</small>}</td>
            <td><span className={`${s.badge} ${['RETENUE','EMBAUCHEE'].includes(c.statut)?s.vert:''}`}>{ETATS[c.statut]}</span></td><td><button className={s.secondaire} aria-label={`Ouvrir la candidature de ${c.nom}`} onClick={()=>setOuverte(c.id)}>Ouvrir</button></td></tr>)}</tbody></table></div>}
        {data.total>25&&<div className={s.pagination}><span>{pluriel(data.total,'candidature')}</span><button className={s.secondaire} disabled={!filtre.decalage} onClick={()=>setFiltre(f=>({...f,decalage:f.decalage-25}))}>Précédent</button>
          <button className={s.secondaire} disabled={filtre.decalage+25>=data.total} onClick={()=>setFiltre(f=>({...f,decalage:f.decalage+25}))}>Suivant</button></div>}</section></>}
    {form?.type==='fiche'&&<Saisie aujourdHui={aujourdHui} onFermer={()=>setForm(null)} onFini={r=>{setForm(null);setOuverte(r.id)}}/>}</>
}

function Candidat({id,revision,peut,onRetour,onModifier,onEmbaucher,onSalarie}){
  const [c,setC]=useState(null),[erreur,setErreur]=useState(''),[occupe,setOccupe]=useState(false),[piece,setPiece]=useState(false),[rev,setRev]=useState(0)
  useEffect(()=>{let vivant=true;api.candidature(id).then(r=>{if(vivant){setC(r);setErreur('')}}).catch(e=>{if(vivant)setErreur(e.message)});return()=>{vivant=false}},[id,revision,rev])
  async function faire(action){if(occupe)return;setOccupe(true);setErreur('');try{await action()}catch(e){setErreur(e.message)}finally{setOccupe(false)}}
  const telecharger=p=>faire(async()=>{const {blob,filename}=await api.telechargerPieceCandidat(id,p.id),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)})
  const embauche=c?.statut==='EMBAUCHEE',modifiable=peut&&c&&!embauche
  return <><button type="button" className={s.lienBouton} onClick={onRetour}>← Toutes les candidatures</button><Erreur message={erreur}/>{!c&&!erreur&&<p role="status">Chargement…</p>}{c&&<>
    <section className={s.carte} aria-label="Candidature"><div className={s.titreFiche}><div><h2>{c.nom}</h2><p>{c.poste} · reçue le {jour(c.date_candidature)}</p></div><span className={`${s.badge} ${['RETENUE','EMBAUCHEE'].includes(c.statut)?s.vert:''}`}>{ETATS[c.statut]}</span>
        <div className={s.actions}>{modifiable&&<button className={s.secondaire} onClick={()=>onModifier(c)}>Modifier</button>}{modifiable&&c.statut==='RETENUE'&&<button className={s.primaire} onClick={()=>onEmbaucher(c)}>Créer le salarié</button>}
          {embauche&&<button className={s.primaire} onClick={()=>onSalarie(c.employe_id)}>Voir la fiche du salarié</button>}</div></div>
      <div className={s.grille}><div><h3>Contact</h3><p>{c.telephone||'Téléphone non renseigné'}</p><p>{c.email||'E-mail non renseigné'}</p></div><div><h3>Adresse</h3><p>{c.adresse||'Non renseignée'}</p></div><div><h3>Niveau d’études</h3><p>{c.niveau_etudes||'Non renseigné'}</p></div>
        {[['formation','Formation'],['experience','Expérience'],['note','Notes']].map(([k,t])=><div key={k}><h3>{t}</h3><p style={{whiteSpace:'pre-wrap'}}>{c[k]||'—'}</p></div>)}</div>
      <p className={s.discret}>À conserver jusqu’au {jour(c.conserver_jusqu_au)}.{c.a_supprimer?' Cette date est passée : supprimez la candidature si vous n’en avez plus besoin.':''}</p></section>
    <section className={s.carte} aria-label="CV et documents"><div className={s.titreFiche}><h2>CV et documents</h2>{modifiable&&<button className={s.secondaire} disabled={!c.depot_possible} onClick={()=>setPiece(true)}>Ajouter un document</button>}</div>
      {!c.depot_possible&&!embauche&&<p className={s.notice}>Les CV sont conservés chiffrés. Pour en ajouter, un administrateur doit d’abord configurer le coffre RH dans l’onglet Habilitations.</p>}
      {!c.pieces.length?<p className={s.discret}>Aucun document.</p>:<ul className={s.documents}>{c.pieces.map(p=><li key={p.id}><span>{PIECES[p.categorie]}<small>{Math.ceil(p.octets/1024)} Ko · ajouté le {jour(p.deposee_at)}</small></span>
        <div className={s.actions}><button className={s.secondaire} disabled={occupe} aria-label={`Télécharger ${PIECES[p.categorie]} ${p.id}`} onClick={()=>telecharger(p)}>Télécharger</button>
          {peut&&<button className={s.secondaire} disabled={occupe} aria-label={`Supprimer ${PIECES[p.categorie]} ${p.id}`} onClick={()=>{if(window.confirm('Supprimer définitivement ce document ?'))faire(async()=>{await api.supprimerPieceCandidat(id,p.id);setRev(v=>v+1)})}}>Supprimer</button>}</div></li>)}</ul>}</section>
    {peut&&<button className={s.secondaire} disabled={occupe} onClick={()=>{if(window.confirm(`Supprimer définitivement la candidature de ${c.nom} et ses documents ?${embauche?' La fiche du salarié est conservée.':''}`))faire(async()=>{await api.supprimerCandidature(id);onRetour()})}}>Supprimer la candidature</button>}
    {piece&&<Document id={id} onFermer={()=>setPiece(false)} onFini={()=>{setPiece(false);setRev(v=>v+1)}}/>}</>}</>
}

function Document({id,onFermer,onFini}){
  const [categorie,setCategorie]=useState('cv'),[fichier,setFichier]=useState(null)
  return <Formulaire titre="Ajouter un document" libelle="Ajouter" onFermer={onFermer} onEnvoyer={async()=>{if(!fichier?.size||fichier.size>4194304)throw new Error('Choisissez un fichier de 4 Mo au maximum.');await api.deposerPieceCandidat(id,categorie,fichier);onFini()}}>
    <Champ label="Type de document"><select value={categorie} onChange={e=>setCategorie(e.target.value)}>{Object.entries(PIECES).map(([k,t])=><option key={k} value={k}>{t}</option>)}</select></Champ>
    <Champ label="Fichier PDF, JPEG ou PNG"><input required type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={e=>setFichier(e.target.files?.[0]||null)}/></Champ>
    <p className={s.discret}>4 Mo au maximum. Le nom du fichier n’est pas conservé.</p></Formulaire>
}

function Saisie({c,aujourdHui,onFermer,onFini}){
  const [v,setV]=useState(()=>c?Object.fromEntries([...FICHE,'date_candidature','conserver_jusqu_au','statut'].map(k=>[k,c[k]??''])):{...Object.fromEntries(FICHE.map(k=>[k,''])),date_candidature:aujourdHui(),conserver_jusqu_au:plusDeuxAns(aujourdHui()),statut:'RECUE'})
  const [informe,setInforme]=useState(!!c),mettre=x=>setV(p=>({...p,...x}))
  const champ=(k,label,props={})=><Champ label={label}><input {...props} value={v[k]} onChange={e=>mettre({[k]:e.target.value})}/></Champ>
  const zone=(k,label)=><Champ label={label}><textarea maxLength={2000} value={v[k]} onChange={e=>mettre({[k]:e.target.value})}/></Champ>
  return <Formulaire titre={c?'Modifier la candidature':'Ajouter une candidature'} libelle="Enregistrer" onFermer={onFermer} onEnvoyer={async()=>{
    const r=await api.enregistrerCandidature(c?.id,{...Object.fromEntries(Object.entries(v).map(([k,x])=>[k,x===''?null:x])),information_confirmee:informe,...(c?{revision:c.revision}:{})});onFini(r)}}>
    <div className={s.grille}>{champ('nom','Nom et prénom',{required:true,maxLength:150})}{champ('poste','Poste demandé',{required:true,maxLength:150})}{champ('telephone','Téléphone',{type:'tel',maxLength:50})}{champ('email','E-mail',{type:'email',maxLength:254})}
      {champ('adresse','Adresse',{maxLength:300})}{champ('niveau_etudes','Niveau d’études',{maxLength:120,list:'niveaux-etudes'})}</div><datalist id="niveaux-etudes">{ETUDES.map(k=><option key={k} value={k}/>)}</datalist>
    {zone('formation','Formation (en bref)')}{zone('experience','Expérience (en bref)')}{zone('note','Notes sur l’entretien')}
    <div className={s.grille}><Champ label="Statut"><select value={v.statut} onChange={e=>mettre({statut:e.target.value})}>{['RECUE','ENTRETIEN','RETENUE','REFUSEE'].map(k=><option key={k} value={k}>{ETATS[k]}</option>)}</select></Champ>
      {champ('date_candidature','Reçue le',{required:true,type:'date',max:aujourdHui()})}{champ('conserver_jusqu_au','À conserver jusqu’au',{required:true,type:'date',min:v.date_candidature})}</div>
    <p className={s.discret}>Deux ans sont proposés ; réduisez cette durée si elle n’est pas utile. Notez seulement ce qui sert au recrutement : pas de santé, de religion ni d’opinion.</p>
    <label className={s.coche}><input required type="checkbox" checked={informe} onChange={e=>setInforme(e.target.checked)}/>Le candidat sait que ses données sont enregistrées pour ce recrutement et il est d’accord.</label></Formulaire>
}
