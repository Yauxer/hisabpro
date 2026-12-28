-- Indemnités de fin de contrat : congés non pris, préavis, licenciement (lot 991). Additive et rejouable, après 138.
-- À exécuter avec le rôle de migration, après sauvegarde.
BEGIN;
DO $$ BEGIN
 IF to_regclass('public.personnel_durees_travail') IS NULL THEN RAISE EXCEPTION 'Installer138 avant139' USING ERRCODE='23514';END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.personnel_fins_contrat (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id),
 employe_id integer NOT NULL,
 date_sortie date NOT NULL CHECK(isfinite(date_sortie)),
 saisie jsonb NOT NULL CHECK(jsonb_typeof(saisie)='object'),
 resultat jsonb NOT NULL CHECK(jsonb_typeof(resultat)='object'),
 revision integer NOT NULL DEFAULT 1 CHECK(revision>0),
 statut varchar(10) NOT NULL DEFAULT 'BROUILLON' CHECK(statut IN ('BROUILLON','APPROUVE','ANNULE')),
 prepare_par integer NOT NULL REFERENCES public.utilisateurs(id),
 cree_at timestamp NOT NULL DEFAULT clock_timestamp(),
 modifie_at timestamp NOT NULL DEFAULT clock_timestamp(),
 decision_par integer REFERENCES public.utilisateurs(id),
 decision_at timestamp,
 motif_decision varchar(500),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.employes(id,societe_id),
 CHECK((statut='BROUILLON')=(decision_par IS NULL) AND (decision_par IS NULL)=(decision_at IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_personnel_fins_contrat_active ON public.personnel_fins_contrat(societe_id,employe_id) WHERE statut IN ('BROUILLON','APPROUVE');
CREATE OR REPLACE FUNCTION public.hisabpro_fin_contrat139() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
 IF TG_OP IN ('DELETE','TRUNCATE') THEN RAISE EXCEPTION 'Conserver l historique des fins de contrat ; annuler' USING ERRCODE='23514';END IF;
 IF (NEW.id,NEW.societe_id,NEW.employe_id,NEW.cree_at) IS DISTINCT FROM (OLD.id,OLD.societe_id,OLD.employe_id,OLD.cree_at) THEN
  RAISE EXCEPTION 'Identité de la fin de contrat figée' USING ERRCODE='23514';END IF;
 IF OLD.statut='BROUILLON' AND NEW.statut='BROUILLON' THEN
  IF NEW.revision<>OLD.revision+1 THEN RAISE EXCEPTION 'Révision périmée' USING ERRCODE='23514';END IF;
  RETURN NEW;END IF;
 IF NOT ((OLD.statut='BROUILLON' AND NEW.statut IN ('APPROUVE','ANNULE')) OR (OLD.statut='APPROUVE' AND NEW.statut='ANNULE')) THEN
  RAISE EXCEPTION 'Fin de contrat déjà traitée' USING ERRCODE='23514';END IF;
 IF (NEW.date_sortie,NEW.saisie,NEW.resultat,NEW.revision,NEW.prepare_par,NEW.modifie_at) IS DISTINCT FROM (OLD.date_sortie,OLD.saisie,OLD.resultat,OLD.revision,OLD.prepare_par,OLD.modifie_at) THEN
  RAISE EXCEPTION 'Fin de contrat figée : annuler et ressaisir' USING ERRCODE='23514';END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS trg_personnel_fins_contrat139 ON public.personnel_fins_contrat;
CREATE TRIGGER trg_personnel_fins_contrat139 BEFORE UPDATE OR DELETE ON public.personnel_fins_contrat FOR EACH ROW EXECUTE FUNCTION public.hisabpro_fin_contrat139();
DROP TRIGGER IF EXISTS trg_personnel_fins_contrat139_truncate ON public.personnel_fins_contrat;
CREATE TRIGGER trg_personnel_fins_contrat139_truncate BEFORE TRUNCATE ON public.personnel_fins_contrat FOR EACH STATEMENT EXECUTE FUNCTION public.hisabpro_fin_contrat139();
REVOKE ALL ON public.personnel_fins_contrat FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='hisabpro') THEN
  GRANT SELECT,INSERT ON public.personnel_fins_contrat TO hisabpro;
  GRANT UPDATE(date_sortie,saisie,resultat,revision,prepare_par,modifie_at,statut,decision_par,decision_at,motif_decision) ON public.personnel_fins_contrat TO hisabpro;
  GRANT USAGE,SELECT ON SEQUENCE public.personnel_fins_contrat_id_seq TO hisabpro;
 END IF;
END $$;
COMMIT;
