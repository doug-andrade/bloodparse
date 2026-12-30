/* PDFium uses HarfBuzz only to leave letters out of new fonts when a file is saved with FPDF_SUBSET_NEW_FONTS, and
 * pdf_save.blood never sets that. With these in their place, 1.2 MB of HarfBuzz stay out of the module. A linker takes a
 * library's functions only for names that nothing before it defines. */
void *hb_blob_create_or_fail(const char *data, unsigned len, int mode, void *user, void *destroy) { __builtin_trap(); }
void hb_blob_destroy(void *blob) { __builtin_trap(); }
const char *hb_blob_get_data(void *blob, unsigned *len) { __builtin_trap(); }
void *hb_face_create(void *blob, unsigned index) { __builtin_trap(); }
void hb_face_destroy(void *face) { __builtin_trap(); }
void *hb_face_reference_blob(void *face) { __builtin_trap(); }
void hb_set_add(void *set, unsigned value) { __builtin_trap(); }
void *hb_subset_input_create_or_fail(void) { __builtin_trap(); }
void hb_subset_input_destroy(void *input) { __builtin_trap(); }
void *hb_subset_input_glyph_set(void *input) { __builtin_trap(); }
void hb_subset_input_set_flags(void *input, unsigned flags) { __builtin_trap(); }
void *hb_subset_or_fail(void *face, void *input) { __builtin_trap(); }
