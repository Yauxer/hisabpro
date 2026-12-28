-- Durée du travail propre à un salarié et quantité travaillée saisie à la main (lot 990). Additive et rejouable, après 136.
-- À exécuter avec le rôle de migration, après sauvegarde.
BEGIN;
DO $$ BEGIN
 IF to_regclass('public.personnel_pointages') IS NULL THEN RAISE EXCEPTION 'Installer136 avant138' USING ERRCODE='23514';END IF;
END $$;
-- Heures ou jours travaillés d'un salarié payé à l'heure ou à la journée, quand le détail par jour n'est pas saisi.
ALTER TABLE public.personnel_pointages ADD COLUMN IF NOT EXISTS quantite_travail numeric(6,2) CHECK(quantite_travail BETWEEN 0 AND 744);
-- heures_semaine et jours vides = le salarié suit de nouveau la durée de la société.
CREATE TABLE IF NOT EXISTS public.personnel_durees_travail (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id),
 employe_id integer NOT NULL,
 a_partir_de date NOT NULL CHECK(isfinite(a_partir_de) AND extract(day FROM a_partir_de)=1),
 heures_semaine numeric(4,2) CHECK(heures_semaine BETWEEN 1 AND 60),
 jours smallint[] CHECK(cardinality(jours) BETWEEN 1 AND 7 AND jours <@ ARRAY[1,2,3,4,5,6,7]::smallint[] AND array_position(jours,NULL) IS NULL),
 motif varchar(500) NOT NULL CHECK(length(btrim(motif))>0),
 auteur_id integer NOT NULL REFERENCES public.utilisateurs(id),
 cree_at timestamp NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.employes(id,societe_id),
 CHECK((heures_semaine IS NULL)=(jours IS NULL))
);
CREATE INDEX IF NOT EXISTS ix_personnel_durees_travail ON public.personnel_durees_travail(societe_id,employe_id,a_partir_de,id);
CREATE OR REPLACE FUNCTION public.hisabpro_duree_travail138() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
 IF TG_TABLE_NAME='personnel_durees_travail' THEN
  RAISE EXCEPTION 'Conserver l historique de la durée du travail ; ajouter un réglage' USING ERRCODE='23514';END IF;
 IF NOT (OLD.statut='BROUILLON' AND NEW.statut='BROUILLON') AND NEW.quantite_travail IS DISTINCT FROM OLD.quantite_travail THEN
  RAISE EXCEPTION 'Pointage figé : annuler et ressaisir' USING ERRCODE='23514';END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS trg_personnel_pointages138 ON public.personnel_pointages;
CREATE TRIGGER trg_personnel_pointages138 BEFORE UPDATE ON public.personnel_pointages FOR EACH ROW EXECUTE FUNCTION public.hisabpro_duree_travail138();
DROP TRIGGER IF EXISTS trg_personnel_durees_travail138 ON public.personnel_durees_travail;
CREATE TRIGGER trg_personnel_durees_travail138 BEFORE UPDATE OR DELETE ON public.personnel_durees_travail FOR EACH ROW EXECUTE FUNCTION public.hisabpro_duree_travail138();
DROP TRIGGER IF EXISTS trg_personnel_durees_travail138_truncate ON public.personnel_durees_travail;
CREATE TRIGGER trg_personnel_durees_travail138_truncate BEFORE TRUNCATE ON public.personnel_durees_travail FOR EACH STATEMENT EXECUTE FUNCTION public.hisabpro_duree_travail138();
REVOKE ALL ON public.personnel_durees_travail FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='hisabpro') THEN
  GRANT SELECT,INSERT ON public.personnel_durees_travail TO hisabpro;
  GRANT UPDATE(quantite_travail) ON public.personnel_pointages TO hisabpro;
  GRANT USAGE,SELECT ON SEQUENCE public.personnel_durees_travail_id_seq TO hisabpro;
 END IF;
END $$;
COMMIT;
