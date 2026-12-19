-- Apparence des documents commerciaux (lot 983) : couleur, modèle de mise en page et police
-- des factures, devis, bons et avoirs, par société. Additive et rejouable.
-- Sans ligne pour une société, les documents gardent leur rendu d'origine.
-- À exécuter avec le rôle de migration, après sauvegarde.
BEGIN;
CREATE TABLE IF NOT EXISTS public.societe_apparence_documents (
 societe_id integer PRIMARY KEY REFERENCES public.societes(id) ON DELETE CASCADE,
 couleur varchar(7) CHECK (couleur IS NULL OR couleur ~ '^#[0-9A-F]{6}$'),
 modele varchar(20) NOT NULL DEFAULT 'classique' CHECK (modele IN ('classique','bandeau','sobre')),
 police varchar(20) NOT NULL DEFAULT 'helvetica' CHECK (police IN ('helvetica','times')),
 modifie_par integer REFERENCES public.utilisateurs(id) ON DELETE SET NULL,
 modifie_le timestamp NOT NULL DEFAULT clock_timestamp()
);
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='hisabpro') THEN
  GRANT SELECT,INSERT,UPDATE ON public.societe_apparence_documents TO hisabpro;
 END IF;
END $$;
COMMIT;
