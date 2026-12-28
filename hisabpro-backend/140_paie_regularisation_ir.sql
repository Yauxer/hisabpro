-- Régularisation annuelle de l'IR salarial : situation de l'année par salarié (lot 992). Additive et rejouable, après 139.
-- À exécuter avec le rôle de migration, après sauvegarde.
BEGIN;
DO $$ BEGIN
 IF to_regclass('public.personnel_fins_contrat') IS NULL THEN RAISE EXCEPTION 'Installer139 avant140' USING ERRCODE='23514';END IF;
END $$;
-- Ajouts seulement : la dernière ligne d'un salarié et d'une année s'applique.
CREATE TABLE IF NOT EXISTS public.paie_ir_situations (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id),
 employe_id integer NOT NULL,
 annee integer NOT NULL CHECK(annee BETWEEN 2026 AND 2100),
 seul_employeur boolean,
 reprise jsonb CHECK(reprise IS NULL OR jsonb_typeof(reprise)='object'),
 motif varchar(500) NOT NULL CHECK(length(btrim(motif))>0),
 auteur_id integer NOT NULL REFERENCES public.utilisateurs(id),
 cree_at timestamp NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.employes(id,societe_id)
);
CREATE INDEX IF NOT EXISTS ix_paie_ir_situations ON public.paie_ir_situations(societe_id,employe_id,annee,id);
CREATE OR REPLACE FUNCTION public.hisabpro_ir_situations140() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
 RAISE EXCEPTION 'Situation annuelle IR conservée ; ajouter une nouvelle saisie' USING ERRCODE='23514';
END $$;
DROP TRIGGER IF EXISTS trg_paie_ir_situations140 ON public.paie_ir_situations;
CREATE TRIGGER trg_paie_ir_situations140 BEFORE UPDATE OR DELETE ON public.paie_ir_situations FOR EACH ROW EXECUTE FUNCTION public.hisabpro_ir_situations140();
DROP TRIGGER IF EXISTS trg_paie_ir_situations140_truncate ON public.paie_ir_situations;
CREATE TRIGGER trg_paie_ir_situations140_truncate BEFORE TRUNCATE ON public.paie_ir_situations FOR EACH STATEMENT EXECUTE FUNCTION public.hisabpro_ir_situations140();
REVOKE ALL ON public.paie_ir_situations FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='hisabpro') THEN
  GRANT SELECT,INSERT ON public.paie_ir_situations TO hisabpro;
  GRANT USAGE,SELECT ON SEQUENCE public.paie_ir_situations_id_seq TO hisabpro;
 END IF;
END $$;
COMMIT;
