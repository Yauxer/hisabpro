-- Liasse : saisie des locations et des emprunts auprès des associés et des tiers (lot 999). Additive et rejouable, après 140.
-- À exécuter avec le rôle de migration, après sauvegarde.
BEGIN;
DO $$ BEGIN
 IF to_regclass('public.liasses_fiscales_archives') IS NULL THEN RAISE EXCEPTION 'Installer027 avant141' USING ERRCODE='23514';END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.liasse_contrats_saisies (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id) ON DELETE CASCADE,
 exercice integer NOT NULL CHECK(exercice BETWEEN 2000 AND 2100),
 code varchar(20) NOT NULL CHECK(code IN ('LOCATIONS','INTERETS')),
 contenu jsonb NOT NULL CHECK(jsonb_typeof(contenu)='object'),
 updated_by integer REFERENCES public.utilisateurs(id) ON DELETE SET NULL,
 updated_at timestamp NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(societe_id,exercice,code)
);
-- Une saisie reprise dans une liasse finalisée ne change plus.
CREATE OR REPLACE FUNCTION public.hisabpro_liasse_contrats141() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
 IF TG_OP='UPDATE' AND (NEW.contenu,NEW.societe_id,NEW.exercice,NEW.code) IS NOT DISTINCT FROM (OLD.contenu,OLD.societe_id,OLD.exercice,OLD.code) THEN RETURN NEW;END IF;
 IF EXISTS(SELECT 1 FROM public.liasses_fiscales_archives a WHERE a.societe_id=NEW.societe_id AND a.exercice=NEW.exercice)
  OR (TG_OP='UPDATE' AND EXISTS(SELECT 1 FROM public.liasses_fiscales_archives a WHERE a.societe_id=OLD.societe_id AND a.exercice=OLD.exercice)) THEN
  RAISE EXCEPTION 'Liasse finalisée : saisie verrouillée' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS trg_liasse_contrats141 ON public.liasse_contrats_saisies;
CREATE TRIGGER trg_liasse_contrats141 BEFORE INSERT OR UPDATE ON public.liasse_contrats_saisies FOR EACH ROW EXECUTE FUNCTION public.hisabpro_liasse_contrats141();
REVOKE ALL ON public.liasse_contrats_saisies FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='hisabpro') THEN
  GRANT SELECT,INSERT,UPDATE ON public.liasse_contrats_saisies TO hisabpro;
  GRANT USAGE,SELECT ON SEQUENCE public.liasse_contrats_saisies_id_seq TO hisabpro;
 END IF;
END $$;
COMMIT;
