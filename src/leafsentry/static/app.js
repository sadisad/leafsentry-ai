"use strict";

const tabTriage = document.querySelector("#tab-triage");
const tabSuitability = document.querySelector("#tab-suitability");
const panelTriage = document.querySelector("#panel-triage");
const panelSuitability = document.querySelector("#panel-suitability");

const form = document.querySelector("#upload-form");
const fileInput = document.querySelector("#file-input");
const cameraInput = document.querySelector("#camera-input");
const cameraButton = document.querySelector("#camera-button");
const dropZone = document.querySelector("#drop-zone");
const inspectButton = document.querySelector("#inspect-button");
const resetButton = document.querySelector("#reset-button");
const previewShell = document.querySelector("#preview-shell");
const previewImage = document.querySelector("#preview-image");
const previewName = document.querySelector("#preview-name");
const previewSize = document.querySelector("#preview-size");
const message = document.querySelector("#message");
const result = document.querySelector("#result");
const batchResult = document.querySelector("#batch-result");
const resultEmpty = document.querySelector("#result-empty");
const cropSelector = document.querySelector("#crop-selector");
const cropClassesList = document.querySelector("#crop-classes-list");
const cropScopeNote = document.querySelector("#crop-scope-note");
const cropUnavailableNote = document.querySelector("#crop-unavailable-note");
const cropUnavailableBody = document.querySelector("#crop-unavailable-body");
const curlSnippet = document.querySelector("#curl-snippet");
const copyCurlButton = document.querySelector("#copy-curl-button");

const suitForm = document.querySelector("#suitability-form");
const suitLat = document.querySelector("#suit-lat");
const suitLon = document.querySelector("#suit-lon");
const suitAuto = document.querySelector("#suit-auto");
const suitElev = document.querySelector("#suit-elev");
const suitSeason = document.querySelector("#suit-season");
const suitDrainage = document.querySelector("#suit-drainage");
const suitWater = document.querySelector("#suit-water");
const suitSubmit = document.querySelector("#suit-submit");
const suitMessage = document.querySelector("#suit-message");
const suitEmpty = document.querySelector("#suit-empty");
const suitResult = document.querySelector("#suit-result");
const geoButton = document.querySelector("#geo-button");
const oobPreset = document.querySelector("#oob-preset");

const I18N = {
  en: {
    tab_triage: "Leaf Triage",
    tab_suitability: "Crop Suitability",
    nav_docs: "API docs",
    triage_title: "Leaf Disease Triage",
    triage_lead:
      "Upload a leaf photo to run image-quality checks and calibrated classification with selective abstention.",
    policy_conf: "Min confidence",
    policy_margin: "Min margin",
    policy_limit: "Upload limit",
    pane_input_title: "Input & crop model",
    btn_clear: "Clear image",
    label_target_crop: "Target crop",
    crop_planned_title: "Planned crop · fail-closed gate",
    drop_title: "Choose or drop 1–10 leaf photos",
    drop_help: "JPEG, PNG, or WebP up to 5 MB each · min 96\u00A0×\u00A096\u00A0px",
    capture_tip:
      "Field tip: bright daylight, frame one leaf clearly, and hold steady to avoid blur.",
    btn_camera: "Take photo",
    btn_inspect: "Inspect image",
    btn_inspect_batch: "Inspect batch",
    btn_inspecting: "Inspecting…",
    sample_bean_label: "Try a bean sample",
    sample_paddy_label: "Try a paddy sample",
    sample_bean_clear: "Clear diseased leaf",
    sample_bean_ambig: "Ambiguous leaf",
    sample_bean_dark: "Underexposed photo",
    sample_batch_plot: "Plot batch (3 leaves)",
    batch_readout_title: "Plot scouting readout",
    batch_total: "Photos",
    batch_accepted: "Accepted",
    batch_abstained: "Abstained",
    batch_filter_all: "All leaves",
    batch_symptomatic: "Symptomatic",
    batch_items_heading: "Per-photo readouts",
    batch_max_limit: "Maximum 10 photos per batch — using the first 10 selected files.",
    batch_sig_healthy: "Healthy consensus",
    batch_sig_symptomatic: "Symptoms detected",
    batch_sig_mixed: "Mixed / inconclusive",
    batch_sig_insufficient: "Insufficient evidence",
    history_title: "Recent field log (saved locally)",
    btn_export_csv: "Export CSV",
    btn_clear_log: "Clear",
    btn_copy_link: "Copy share link",
    btn_link_copied: "Link copied",
    history_mode_single: "Single leaf",
    history_mode_batch: "Plot batch",
    history_mode_suitability: "Site screening",
    history_filter_all: "All entries",
    sample_paddy_blast: "Rice blast leaf",
    sample_paddy_healthy: "Healthy paddy leaf",
    sample_paddy_ood: "Wrong plant · Bean (OOD)",
    supported_classes: "Supported classes",
    readout_title: "Inspection readout",
    badge_waiting: "Waiting for image",
    empty_triage_copy:
      "Uploads pass through two deterministic gates before any class label is returned. Blurry, poorly exposed, or ambiguous photos abstain instead of returning a forced guess.",
    step1_title: "Image quality gate",
    step1_desc:
      "Checks file signature, resolution bounds, brightness, contrast, and focus sharpness.",
    step2_title: "Calibrated prediction & abstention",
    step2_desc:
      "Applies temperature scaling to revision-pinned logits and accepts only when confidence and top-two margin clear policy thresholds.",
    reproduce_terminal: "Reproduce from terminal",
    btn_copy_curl: "Copy curl",
    btn_copied: "Copied",
    btn_export_json: "Export JSON",
    btn_print_report: "Print report",
    metric_conf: "Confidence",
    metric_margin: "Top-2 margin",
    metric_entropy: "Entropy",
    metric_latency: "Latency",
    heading_class_probs: "Class probabilities",
    heading_quality: "Image quality metrics",
    audit_trace: "Audit trace",
    trace_req: "Request ID",
    trace_crop: "Crop",
    trace_rev: "Model revision",
    trace_policy: "Policy",
    suit_title: "Indonesian Crop Suitability",
    suit_lead:
      "Rank smallholder crop compatibility from coordinates using live Open-Meteo elevation and 14-day rainfall lookup, validated for Indonesian agro-climate bounds (0–2,600 m).",
    suit_input_title: "Location & field inputs",
    btn_geo: "Use my location",
    suit_sites_label: "Indonesian reference sites",
    btn_oob: "Test out-of-bounds",
    preset_lembang: "Lembang · Highland",
    preset_garut: "Garut · Midland",
    preset_karawang: "Karawang · Lowland",
    preset_dieng: "Dieng · High-altitude",
    btn_use_gps: "Use my GPS",
    gps_locating: "Detecting GPS coordinates...",
    gps_ready: "Coordinates filled from device GPS.",
    gps_unsupported: "Browser geolocation is not available on this device.",
    gps_denied: "Could not read GPS location. Enter coordinates manually or choose a preset.",
    field_lat: "Latitude",
    field_lon: "Longitude",
    field_drainage: "Soil drainage",
    opt_moderate: "Moderate",
    opt_well_drained: "Well drained",
    opt_poor: "Poor / waterlogged",
    field_water: "Water access",
    opt_rainfed: "Rainfed (Tadah hujan)",
    opt_irrigated: "Irrigated (Irigasi)",
    field_auto: "Fetch elevation & 14-day rainfall from Open-Meteo",
    override_summary: "Manual elevation & season overrides",
    field_elev: "Elevation (m)",
    field_season: "Season",
    opt_season_auto: "Auto from rainfall",
    opt_season_wet: "Wet (Musim hujan)",
    opt_season_trans: "Transition (Pancaroba)",
    opt_season_dry: "Dry (Musim kemarau)",
    btn_screen: "Screen suitability",
    btn_screening: "Screening…",
    suit_readout_title: "Suitability readout",
    badge_ready_screen: "Ready to screen",
    empty_suit_copy:
      "Select a reference site or enter coordinates to rank smallholder crops across Indonesian elevation bands. Coordinates outside Indonesia or above 2,600 m abstain cleanly.",
    zone_lowland: "Lowland",
    zone_midland: "Midland",
    zone_highland: "Highland",
    zone_oob: "Out of bounds",
    zone_oob_range: ">2,600 m / outside ID",
    catalog_title: "Indonesian crop reference",
    catalog_profiles_unit: "profiles",
    catalog_filter_all: "All crops",
    catalog_hint: "Elevation bands, seasons & drainage",
    catalog_triage_badge: "Visual triage ready",
    env_elev: "Elevation",
    env_rain: "14-day rainfall",
    env_season: "Season",
    env_field: "Field profile",
    heading_ranked_crops: "Ranked crop compatibility",
    scope_prefix: "Scope boundary:",
    scope_body:
      "Educational engineering demo. This is not a field-validated diagnosis and provides no treatment recommendation or substitute for local agricultural extension advice.",
    footer_copy:
      "LeafSentry AI · Revision-pinned computer vision triage and deterministic Indonesian agro-climatic screening.",
    footer_api: "API reference",
    footer_openapi: "OpenAPI JSON",
    footer_stats: "Live stats",
    status_ready: "Model ready",
    status_standby: "Model on-demand",
    status_unavailable: "API unavailable",
    badge_selected: "Selected",
    badge_active: "Ready",
    badge_ondemand: "On-demand",
    badge_planned: "Planned · 503",
    classes_word: "classes",
    decision_accepted: "Accepted",
    decision_abstained: "Abstained",
    needs_review: "Needs human review",
    accepted_reason:
      "Prediction cleared both confidence and class-separation policy thresholds.",
    abstained_prefix: "Abstained due to:",
    no_scores_quality:
      "No class scores were produced because the image stopped at the quality gate.",
    quality_passed_copy:
      "Image passed resolution, exposure, contrast, and sharpness gates.",
    quality_failed_prefix: "Quality findings:",
    qm_dimensions: "Dimensions",
    qm_format: "Format",
    qm_gate: "Quality gate",
    qm_passed: "Passed",
    qm_rejected: "Rejected",
    qm_brightness: "Brightness",
    qm_contrast: "Contrast",
    qm_sharpness: "Sharpness",
    msg_inspecting: "Inspecting image quality and calibrated uncertainty…",
    msg_inspect_failed: "Inspection failed.",
    msg_sample_failed: "Failed to load sample image.",
    suit_zone_suffix: "zone",
    suit_oob: "Out of coverage",
    suit_ranked_suffix:
      "Indonesian crop profiles ranked for this location and field profile.",
    suit_provenance_prefix: "Environmental data source:",
    suit_triage_avail: "Visual leaf triage available",
    suit_open_triage: "Open Leaf Triage",
    suit_resolving: "Resolving agro-climatic profile…",
    suit_failed: "Suitability screening failed.",
    geo_unsupported:
      "Browser geolocation is not available; enter coordinates manually.",
    geo_requesting: "Requesting browser location…",
    geo_failed: "Location access declined or unavailable",
  },
  id: {
    tab_triage: "Triase Daun",
    tab_suitability: "Kesesuaian Tanaman",
    nav_docs: "Dok. API",
    triage_title: "Triase Penyakit Daun",
    triage_lead:
      "Unggah atau potret daun untuk cek kualitas foto dan klasifikasi terkalibrasi dengan penolakan otomatis (abstain) saat bukti lemah.",
    policy_conf: "Min. yakin",
    policy_margin: "Min. margin",
    policy_limit: "Batas unggah",
    pane_input_title: "Input & model tanaman",
    btn_clear: "Hapus foto",
    label_target_crop: "Tanaman target",
    crop_planned_title: "Tanaman terencana · fail-closed",
    drop_title: "Pilih atau seret 1–10 foto daun",
    drop_help: "JPEG, PNG, atau WebP maks. 5 MB/foto · min. 96\u00A0×\u00A096\u00A0px",
    capture_tip:
      "Tips lapangan: cahaya alami terang, fokus pada 1 helai daun, dan tahan stabil agar tidak buram.",
    btn_camera: "Ambil foto",
    btn_inspect: "Periksa foto",
    btn_inspect_batch: "Periksa batch",
    btn_inspecting: "Memeriksa…",
    sample_bean_label: "Coba contoh daun buncis",
    sample_paddy_label: "Coba contoh daun padi",
    sample_bean_clear: "Daun sakit jelas",
    sample_bean_ambig: "Daun ambigu",
    sample_bean_dark: "Foto terlalu gelap",
    sample_batch_plot: "Batch plot (3 daun)",
    batch_readout_title: "Ringkasan pantauan petak",
    batch_total: "Jumlah foto",
    batch_accepted: "Diterima",
    batch_abstained: "Ditahan",
    batch_filter_all: "Semua daun",
    batch_symptomatic: "Bergejala",
    batch_items_heading: "Hasil per foto",
    batch_max_limit: "Maksimal 10 foto per batch — memproses 10 berkas pertama.",
    batch_sig_healthy: "Konsensus sehat",
    batch_sig_symptomatic: "Gejala terdeteksi",
    batch_sig_mixed: "Campuran / belum pasti",
    batch_sig_insufficient: "Bukti belum cukup",
    history_title: "Riwayat pemeriksaan (tersimpan lokal)",
    btn_export_csv: "Ekspor CSV",
    btn_clear_log: "Hapus",
    btn_copy_link: "Salin tautan",
    btn_link_copied: "Tautan disalin",
    history_mode_single: "Foto tunggal",
    history_mode_batch: "Batch petak",
    history_mode_suitability: "Skrining lahan",
    history_filter_all: "Semua entri",
    sample_paddy_blast: "Daun blas padi",
    sample_paddy_healthy: "Daun padi sehat",
    sample_paddy_ood: "Salah tanaman · Buncis (uji tolak)",
    supported_classes: "Kelas penyakit didukung",
    readout_title: "Hasil pemeriksaan",
    badge_waiting: "Menunggu foto",
    empty_triage_copy:
      "Setiap foto melewati dua gerbang deterministik sebelum label ditampilkan. Foto buram, terlalu gelap/terang, salah tanaman, atau ragu akan ditolak (abstain) alih-alih ditebak paksa.",
    step1_title: "Gerbang kualitas foto",
    step1_desc:
      "Memeriksa format berkas, resolusi minimum, pencahayaan, kontras, dan ketajaman fokus.",
    step2_title: "Prediksi terkalibrasi & abstain",
    step2_desc:
      "Menerapkan temperature scaling pada model terkunci dan hanya menerima prediksi jika kepercayaan serta margin kelas melewati ambang kebijakan.",
    reproduce_terminal: "Uji ulang dari terminal",
    btn_copy_curl: "Salin curl",
    btn_copied: "Tersalin",
    btn_export_json: "Ekspor JSON",
    btn_print_report: "Cetak laporan",
    metric_conf: "Kepercayaan",
    metric_margin: "Margin Top-2",
    metric_entropy: "Entropi",
    metric_latency: "Latensi",
    heading_class_probs: "Probabilitas kelas",
    heading_quality: "Metrik kualitas foto",
    audit_trace: "Jejak audit",
    trace_req: "ID Permintaan",
    trace_crop: "Tanaman",
    trace_rev: "Revisi model",
    trace_policy: "Kebijakan",
    suit_title: "Kesesuaian Tanaman Indonesia",
    suit_lead:
      "Urutkan kecocokan komoditas lahan berdasarkan koordinat memakai data elevasi dan curah hujan 14 hari Open-Meteo untuk zona agroklimat Indonesia (0–2.600 m).",
    suit_input_title: "Lokasi & kondisi lahan",
    btn_geo: "Gunakan lokasi saya",
    suit_sites_label: "Contoh lokasi Indonesia",
    btn_oob: "Uji luar wilayah",
    preset_lembang: "Lembang · Dataran tinggi",
    preset_garut: "Garut · Dataran menengah",
    preset_karawang: "Karawang · Dataran rendah",
    preset_dieng: "Dieng · Pegunungan",
    btn_use_gps: "Gunakan GPS saya",
    gps_locating: "Mendeteksi koordinat GPS...",
    gps_ready: "Koordinat diisi otomatis dari GPS perangkat.",
    gps_unsupported: "Geolokasi browser tidak tersedia di perangkat ini.",
    gps_denied: "Gagal membaca lokasi GPS. Isi koordinat manual atau pilih lokasi contoh.",
    field_lat: "Lintang (Latitude)",
    field_lon: "Bujur (Longitude)",
    field_drainage: "Drainase tanah",
    opt_moderate: "Sedang",
    opt_well_drained: "Baik (tidak menggenang)",
    opt_poor: "Buruk / tergenang",
    field_water: "Akses air",
    opt_rainfed: "Tadah hujan",
    opt_irrigated: "Irigasi",
    field_auto: "Ambil elevasi & hujan 14 hari dari Open-Meteo",
    override_summary: "Atur elevasi & musim secara manual",
    field_elev: "Elevasi (mdpl)",
    field_season: "Musim",
    opt_season_auto: "Otomatis dari curah hujan",
    opt_season_wet: "Musim hujan",
    opt_season_trans: "Pancaroba",
    opt_season_dry: "Musim kemarau",
    btn_screen: "Periksa kesesuaian",
    btn_screening: "Memproses…",
    suit_readout_title: "Hasil kesesuaian lahan",
    badge_ready_screen: "Siap diperiksa",
    empty_suit_copy:
      "Pilih contoh lokasi atau masukkan koordinat untuk melihat peringkat tanaman sesuai ketinggian lahan di Indonesia. Koordinat di luar Indonesia atau di atas 2.600 mdpl akan ditolak aman.",
    zone_lowland: "Dataran rendah",
    zone_midland: "Dataran menengah",
    zone_highland: "Dataran tinggi",
    zone_oob: "Di luar jangkauan",
    zone_oob_range: ">2.600 m / di luar ID",
    catalog_title: "Referensi tanaman Indonesia",
    catalog_profiles_unit: "profil",
    catalog_filter_all: "Semua tanaman",
    catalog_hint: "Rentang elevasi, musim & drainase",
    catalog_triage_badge: "Siap triase visual",
    env_elev: "Elevasi",
    env_rain: "Hujan 14 hari",
    env_season: "Musim",
    env_field: "Profil lahan",
    heading_ranked_crops: "Peringkat kecocokan tanaman",
    scope_prefix: "Batas cakupan:",
    scope_body:
      "Demo rekayasa edukatif. Bukan diagnosis lapangan tervalidasi, bukan rekomendasi pestisida/pengobatan, dan tidak menggantikan saran PPL setempat.",
    footer_copy:
      "LeafSentry AI · Triase visual penyakit daun berbasis model terkunci dan skrining agroklimat Indonesia.",
    footer_api: "Referensi API",
    footer_openapi: "JSON OpenAPI",
    footer_stats: "Statistik langsung",
    status_ready: "Model siap",
    status_standby: "Model siap-panggil",
    status_unavailable: "API tidak tersedia",
    badge_selected: "Dipilih",
    badge_active: "Tersedia",
    badge_ondemand: "Siap-panggil",
    badge_planned: "Terencana · 503",
    classes_word: "kelas",
    decision_accepted: "Diterima",
    decision_abstained: "Abstain",
    needs_review: "Perlu pemeriksaan manual",
    accepted_reason:
      "Prediksi melewati ambang batas kepercayaan dan pemisahan kelas teratas.",
    abstained_prefix: "Abstain karena:",
    no_scores_quality:
      "Skor kelas tidak dihitung karena foto berhenti di gerbang kualitas gambar.",
    quality_passed_copy:
      "Foto lolos pemeriksaan resolusi, pencahayaan, kontras, dan ketajaman.",
    quality_failed_prefix: "Temuan kualitas:",
    qm_dimensions: "Dimensi",
    qm_format: "Format",
    qm_gate: "Gerbang kualitas",
    qm_passed: "Lolos",
    qm_rejected: "Ditolak",
    qm_brightness: "Kecerahan",
    qm_contrast: "Kontras",
    qm_sharpness: "Ketajaman",
    msg_inspecting: "Memeriksa kualitas foto dan ketidakpastian model…",
    msg_inspect_failed: "Pemeriksaan gagal.",
    msg_sample_failed: "Gagal memuat foto contoh.",
    suit_zone_suffix: "",
    suit_oob: "Di luar cakupan wilayah",
    suit_ranked_suffix:
      "profil tanaman Indonesia diurutkan untuk lokasi dan kondisi lahan ini.",
    suit_provenance_prefix: "Sumber data lingkungan:",
    suit_triage_avail: "Triase visual daun tersedia",
    suit_open_triage: "Buka Triase Daun",
    suit_resolving: "Mengambil profil agroklimat…",
    suit_failed: "Pemeriksaan kesesuaian gagal.",
    geo_unsupported:
      "Geolokasi browser tidak tersedia; masukkan koordinat secara manual.",
    geo_requesting: "Meminta izin lokasi browser…",
    geo_failed: "Akses lokasi ditolak atau tidak tersedia",
  },
};

const DEFAULT_CROPS = [
  {
    crop: "bean",
    local_name: "Buncis",
    english_name: "Common bean",
    status: "ready",
    model: { id: "nateraw/vit-base-beans", revision: "41f85ace09a4613c2c65495b3b8465c4ceee1d00" },
    labels: ["angular_leaf_spot", "bean_rust", "healthy"],
    scope_note:
      "Calibrated ViT visual triage on pinned upstream bean dataset; model-level evidence, not field diagnosis.",
  },
  {
    crop: "paddy",
    local_name: "Padi sawah",
    english_name: "Rice (paddy)",
    status: "unconfigured",
    model: null,
    labels: [
      "bacterial_leaf_blight",
      "blast",
      "brown_spot",
      "downy_mildew",
      "normal",
      "tungro",
    ],
    scope_note:
      "Planned per ADR-0001 (Paddy Doctor taxonomy); fails closed until calibrated ONNX weights pass parity and OOD gates.",
  },
];

const RISK_FACTOR_LABELS = {
  en: {
    off_season_wet: "Higher wet-season disease pressure",
    off_season_dry: "Dry-season moisture stress risk",
    off_season_transition: "Transitional weather variability",
    marginal_elevation: "Near elevation limit for this crop",
    outside_optimal_elevation: "Outside optimal elevation band",
    suboptimal_drainage: "Drainage needs bed/ridge management",
    poor_drainage: "High root-rot risk in poor drainage",
    rainfed_dry_risk: "Needs supplemental irrigation in dry spells",
    water_limited: "Water-limited under rainfed conditions",
  },
  id: {
    off_season_wet: "Tekanan penyakit lebih tinggi saat musim hujan",
    off_season_dry: "Risiko kekurangan air saat kemarau",
    off_season_transition: "Cuaca pancaroba berubah-ubah",
    marginal_elevation: "Mendekati batas ketinggian tanaman",
    outside_optimal_elevation: "Di luar rentang ketinggian optimal",
    suboptimal_drainage: "Drainase perlu guludan/bedengan",
    poor_drainage: "Risiko busuk akar tinggi pada lahan tergenang",
    rainfed_dry_risk: "Perlu irigasi tambahan saat kering",
    water_limited: "Ketersediaan air terbatas di lahan tadah hujan",
  },
};

const REASON_LABELS_ID = {
  low_confidence: "kepercayaan model terlalu rendah",
  ambiguous_top_classes: "dua kelas teratas masih ambigu",
  quality_gate_failed: "kualitas foto tidak memenuhi syarat",
  underexposed: "foto terlalu gelap",
  overexposed: "foto terlalu terang / silau",
  low_contrast: "kontras terlalu rendah",
  blurry: "foto buram / kurang fokus",
  low_resolution: "resolusi terlalu kecil",
  outside_indonesia_bounds: "koordinat di luar wilayah Indonesia",
  elevation_out_of_range: "ketinggian di luar rentang 0–2.600 mdpl",
  weather_lookup_unavailable: "data cuaca/elevasi tidak tersedia",
};

const SOURCE_LABELS = {
  en: {
    open_meteo: "Open-Meteo live lookup",
    open_meteo_cache: "Open-Meteo cached lookup",
    manual: "Manual input",
  },
  id: {
    open_meteo: "Data langsung Open-Meteo",
    open_meteo_cache: "Cache Open-Meteo",
    manual: "Input manual",
  },
};

const FIELD_LABELS = {
  en: {
    moderate: "Moderate",
    well_drained: "Well drained",
    poor: "Poor",
    rainfed: "Rainfed",
    irrigated: "Irrigated",
  },
  id: {
    moderate: "Sedang",
    well_drained: "Drainase baik",
    poor: "Tergenang",
    rainfed: "Tadah hujan",
    irrigated: "Irigasi",
  },
};

const SEASON_LABELS_ID = {
  wet: "Musim hujan",
  transition: "Pancaroba",
  dry: "Musim kemarau",
};

const ZONE_LABELS_ID = {
  lowland: "Zona dataran rendah",
  midland: "Zona dataran menengah",
  highland: "Zona dataran tinggi",
};

const TIER_LABELS_ID = {
  high: "Tinggi",
  moderate: "Sedang",
  low: "Rendah",
};

const DISEASE_BILINGUAL_PARTS = {
  angular_leaf_spot: { en: "Angular Leaf Spot", id: "Bercak Daun Bersudut" },
  bean_rust: { en: "Bean Rust", id: "Karat Daun" },
  healthy: { en: "Healthy", id: "Sehat" },
  bacterial_leaf_blight: { en: "Bacterial Leaf Blight", id: "Hawar Daun Bakteri" },
  blast: { en: "Blast", id: "Blas Padi" },
  brown_spot: { en: "Brown Spot", id: "Bercak Coklat" },
  downy_mildew: { en: "Downy Mildew", id: "Bulai" },
  normal: { en: "Normal", id: "Sehat" },
  tungro: { en: "Tungro", id: "Virus Tungro" },
};

const CROP_SCOPE_NOTES_ID = {
  bean: "Triase visual buncis terkalibrasi (ViT) pada dataset referensi terkunci; bukti tingkat model, bukan diagnosis lapangan.",
  paddy:
    "Skrining tingkat model pada 6 kelas Paddy Doctor (Tamil Nadu, India, CC BY 4.0) dengan gerbang penolakan OOD Mahalanobis; belum tervalidasi lapangan Indonesia.",
};

let currentLang = detectInitialLang();
let previewUrl = null;
let selectedFile = null;
let selectedFiles = [];
let triageCrops = DEFAULT_CROPS;
let selectedCrop = "bean";
let lastPredictionPayload = null;
let lastBatchPayload = null;
let lastSuitabilityPayload = null;
let lastReadinessState = { kind: "checking", shortRev: "" };

function detectInitialLang() {
  try {
    const params = new URLSearchParams(window.location.search);
    const fromQuery = params.get("lang");
    if (fromQuery === "id" || fromQuery === "en") return fromQuery;
    const saved = window.localStorage.getItem("leafsentry_lang");
    if (saved === "id" || saved === "en") return saved;
  } catch (_error) {
    // Ignore storage/URL errors in restricted contexts.
  }
  return "en";
}

function t(key) {
  return (I18N[currentLang] && I18N[currentLang][key]) || I18N.en[key] || key;
}

function setText(selector, value) {
  const element = document.querySelector(selector);
  if (element) element.textContent = value;
}

function percent(value) {
  return value === null || value === undefined ? "—" : `${(value * 100).toFixed(1)}%`;
}

function diseaseParts(value) {
  const pair = DISEASE_BILINGUAL_PARTS[value];
  if (!pair) return { main: titleCase(value), sub: "" };
  return currentLang === "id"
    ? { main: pair.id, sub: pair.en }
    : { main: pair.en, sub: pair.id };
}

function diseaseLabel(value) {
  const parts = diseaseParts(value);
  return parts.sub ? `${parts.main} · ${parts.sub}` : parts.main;
}

function diseaseChipLabel(value) {
  const pair = DISEASE_BILINGUAL_PARTS[value];
  if (!pair) return titleCase(value);
  return currentLang === "id" ? pair.id : pair.en;
}

function humanLabel(value) {
  return String(value).replaceAll("_", " ");
}

function localizedReason(code) {
  if (currentLang === "id" && REASON_LABELS_ID[code]) {
    return REASON_LABELS_ID[code];
  }
  return humanLabel(code);
}

function titleCase(value) {
  const clean = humanLabel(value);
  return clean ? clean.charAt(0).toUpperCase() + clean.slice(1) : "";
}

function humanRisk(code) {
  return (RISK_FACTOR_LABELS[currentLang] && RISK_FACTOR_LABELS[currentLang][code]) || titleCase(code);
}

function clearChildren(element) {
  while (element.firstChild) element.removeChild(element.firstChild);
}

function applyLanguage(lang, persist = true) {
  currentLang = lang === "id" ? "id" : "en";
  document.documentElement.lang = currentLang;
  if (persist) {
    try {
      window.localStorage.setItem("leafsentry_lang", currentLang);
    } catch (_error) {
      // Ignore storage errors.
    }
  }
  document.querySelectorAll(".lang-btn[data-lang]").forEach((btn) => {
    btn.setAttribute("aria-pressed", String(btn.dataset.lang === currentLang));
  });
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (key) el.textContent = t(key);
  });
  renderCropSelector();
  renderReadinessLabel();
  if (lastPredictionPayload && !result.hidden) {
    renderResult(lastPredictionPayload, false);
  }
  if (lastBatchPayload && batchResult && !batchResult.hidden) {
    renderBatchResult(lastBatchPayload, false);
  }
  renderHistoryPanel();
  renderCropCatalog();
  if (lastSuitabilityPayload && !suitResult.hidden) {
    renderSuitability(lastSuitabilityPayload, false);
  }
}

document.querySelectorAll(".lang-btn[data-lang]").forEach((btn) => {
  btn.addEventListener("click", () => applyLanguage(btn.dataset.lang || "en"));
});

function activateMode(mode) {
  const isTriage = mode !== "suitability";
  tabTriage.setAttribute("aria-selected", String(isTriage));
  tabSuitability.setAttribute("aria-selected", String(!isTriage));
  panelTriage.hidden = !isTriage;
  panelSuitability.hidden = isTriage;
  const nextHash = isTriage ? "#triage" : "#suitability";
  if (window.location.hash !== nextHash) {
    history.replaceState(null, "", nextHash);
  }
}

tabTriage.addEventListener("click", () => activateMode("triage"));
tabSuitability.addEventListener("click", () => activateMode("suitability"));

function getSelectedCropMeta() {
  return triageCrops.find((item) => item.crop === selectedCrop) || triageCrops[0];
}

function cropBadgeSpec(status, isSelected) {
  if (status === "ready") {
    return isSelected
      ? { text: t("badge_selected"), cls: "badge-ok" }
      : { text: t("badge_active"), cls: "badge-neutral" };
  }
  if (status === "not_ready") return { text: t("badge_ondemand"), cls: "badge-neutral" };
  return { text: t("badge_planned"), cls: "badge-warn" };
}

function renderCropSelector() {
  clearChildren(cropSelector);
  triageCrops.forEach((item) => {
    const isSelected = item.crop === selectedCrop;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "crop-option";
    button.setAttribute("role", "radio");
    button.setAttribute("aria-checked", String(isSelected));

    const top = document.createElement("div");
    top.className = "crop-option-top";

    const title = document.createElement("span");
    title.className = "crop-option-title";
    title.textContent = currentLang === "id" ? item.local_name : item.english_name;

    const spec = cropBadgeSpec(item.status, isSelected);
    const status = document.createElement("span");
    status.className = `badge ${spec.cls}`;
    status.textContent = spec.text;

    const sub = document.createElement("span");
    sub.className = "crop-option-sub";
    sub.textContent =
      currentLang === "id"
        ? `${item.labels.length} ${t("classes_word")} · ${item.crop === "paddy" ? "ONNX OOD" : "ViT"}`
        : `${item.local_name} · ${item.labels.length} ${t("classes_word")}`;

    top.append(title, status);
    button.append(top, sub);
    button.addEventListener("click", () => {
      selectedCrop = item.crop;
      renderCropSelector();
    });
    cropSelector.appendChild(button);
  });

  const active = getSelectedCropMeta();
  clearChildren(cropClassesList);
  active.labels.forEach((label) => {
    const li = document.createElement("li");
    li.textContent = diseaseChipLabel(label);
    cropClassesList.appendChild(li);
  });
  cropScopeNote.textContent =
    currentLang === "id" && CROP_SCOPE_NOTES_ID[active.crop]
      ? CROP_SCOPE_NOTES_ID[active.crop]
      : active.scope_note;

  const isUnconfigured = active.status === "unconfigured";
  cropUnavailableNote.hidden = !isUnconfigured;
  if (isUnconfigured) {
    cropUnavailableBody.textContent =
      currentLang === "id"
        ? `Bobot model ${active.local_name.toLowerCase()} terkalibrasi belum aktif. Permintaan crop=${active.crop} sengaja mengembalikan HTTP 503 (crop_model_unavailable) agar tidak salah memakai model tanaman lain.`
        : `No calibrated ${active.english_name.toLowerCase()} weights are active yet. Submitting with crop=${active.crop} intentionally returns HTTP 503 (crop_model_unavailable) rather than running the bean classifier on the wrong plant.`;
  }

  setText(
    "#sample-strip-label",
    active.crop === "paddy" ? t("sample_paddy_label") : t("sample_bean_label")
  );
  document.querySelectorAll(".sample-chip[data-crop]").forEach((chip) => {
    chip.hidden = chip.dataset.crop !== active.crop;
  });

  curlSnippet.textContent = `curl --fail-with-body \\\n  -F 'file=@leaf.jpg' \\\n  '${window.location.origin}/v1/predictions?crop=${encodeURIComponent(active.crop)}'`;
}

async function loadCropRegistry() {
  try {
    const response = await fetch("/v1/predictions/crops", {
      headers: { Accept: "application/json" },
    });
    if (!response.ok) return;
    const payload = await response.json();
    if (Array.isArray(payload.crops) && payload.crops.length > 0) {
      triageCrops = payload.crops;
      renderCropSelector();
    }
  } catch (_error) {
    // Keep built-in fallback crop metadata when offline.
  }
}

function clearSampleActive() {
  document.querySelectorAll(".sample-chip.active").forEach((el) => el.classList.remove("active"));
}

function setFile(file, activeSampleChip = null) {
  if (!file) return;
  setFiles([file], activeSampleChip);
}

function setFiles(fileList, activeSampleChip = null) {
  const arr = Array.from(fileList || []).filter(Boolean);
  if (!arr.length) return;
  const capped = arr.slice(0, 10);
  selectedFiles = capped;
  selectedFile = capped[0];
  clearSampleActive();
  if (activeSampleChip) activeSampleChip.classList.add("active");
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = URL.createObjectURL(capped[0]);
  previewImage.src = previewUrl;
  const totalKb = capped.reduce((sum, f) => sum + (f.size || 0), 0) / 1024;
  previewName.textContent =
    capped.length > 1
      ? `${capped.length} ${t("batch_total").toLowerCase()} · ${capped[0].name || "image-1"}`
      : capped[0].name || "Selected image";
  previewSize.textContent = `${totalKb.toFixed(1)} KB`;
  previewShell.hidden = false;
  dropZone.hidden = true;
  resetButton.hidden = false;
  inspectButton.disabled = false;
  inspectButton.textContent =
    capped.length > 1 ? `${t("btn_inspect_batch")} (${capped.length})` : t("btn_inspect");
  message.textContent = arr.length > 10 ? t("batch_max_limit") : "";
  message.classList.toggle("neutral", arr.length > 10);
  lastPredictionPayload = null;
  lastBatchPayload = null;
  result.hidden = true;
  if (batchResult) batchResult.hidden = true;
  resultEmpty.hidden = false;
}

function resetConsole() {
  clearSampleActive();
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  selectedFile = null;
  selectedFiles = [];
  lastPredictionPayload = null;
  lastBatchPayload = null;
  form.reset();
  if (cameraInput) cameraInput.value = "";
  previewImage.removeAttribute("src");
  if (batchResult) batchResult.hidden = true;
  previewShell.hidden = true;
  dropZone.hidden = false;
  resetButton.hidden = true;
  inspectButton.disabled = true;
  inspectButton.textContent = t("btn_inspect");
  inspectButton.removeAttribute("aria-busy");
  message.textContent = "";
  message.classList.remove("neutral");
  result.hidden = true;
  resultEmpty.hidden = false;
  fileInput.focus();
}

function renderScores(scores) {
  const list = document.querySelector("#score-list");
  clearChildren(list);
  if (!scores || scores.length === 0) {
    const empty = document.createElement("p");
    empty.className = "sub-copy";
    empty.textContent = t("no_scores_quality");
    list.appendChild(empty);
    return;
  }
  scores.forEach((score) => {
    const row = document.createElement("div");
    const label = document.createElement("span");
    const main = document.createElement("span");
    const track = document.createElement("span");
    const fill = document.createElement("span");
    const value = document.createElement("span");
    const parts = diseaseParts(score.label);
    row.className = "score-row";
    label.className = "score-label";
    main.className = "score-label-main";
    main.textContent = parts.main;
    label.appendChild(main);
    if (parts.sub) {
      const sub = document.createElement("span");
      sub.className = "score-label-sub";
      sub.textContent = parts.sub;
      label.appendChild(sub);
    }
    track.className = "score-track";
    fill.className = "score-fill";
    value.className = "score-value";
    const pctVal = Math.max(0, Math.min(100, score.probability * 100));
    fill.style.width = pctVal > 0 && pctVal < 1.5 ? "1.5%" : `${pctVal}%`;
    value.textContent = percent(score.probability);
    track.appendChild(fill);
    row.append(label, track, value);
    list.appendChild(row);
  });
}

function scrollOutputIntoViewOnMobile(targetEl) {
  if (window.innerWidth > 960 || !targetEl) return;
  const pane = targetEl.closest(".pane-output") || targetEl;
  const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  pane.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
}

function appendMetric(list, name, value) {
  const row = document.createElement("div");
  const term = document.createElement("dt");
  const detail = document.createElement("dd");
  term.textContent = name;
  detail.textContent = value;
  row.append(term, detail);
  list.appendChild(row);
}

function renderResult(payload, shouldFocus = true) {
  lastPredictionPayload = payload;
  const accepted = payload.decision === "accepted";
  const badge = document.querySelector("#decision-badge");
  badge.textContent = accepted ? t("decision_accepted") : t("decision_abstained");
  badge.className = `badge ${accepted ? "badge-ok" : "badge-warn"}`;

  setText("#result-label", accepted ? diseaseLabel(payload.prediction) : t("needs_review"));
  setText(
    "#result-reason",
    accepted
      ? t("accepted_reason")
      : `${t("abstained_prefix")} ${payload.abstention_reasons.map(localizedReason).join(", ")}.`
  );
  setText("#confidence-value", percent(payload.confidence));
  setText("#margin-value", percent(payload.margin));
  setText("#entropy-value", percent(payload.normalized_entropy));
  setText("#latency-value", `${payload.latency_ms.toFixed(1)} ms`);
  renderScores(payload.scores);

  const findings = payload.quality.findings;
  setText(
    "#quality-summary",
    payload.quality.passed
      ? t("quality_passed_copy")
      : `${t("quality_failed_prefix")} ${findings.map(localizedReason).join(", ")}.`
  );

  const qualityList = document.querySelector("#quality-metrics");
  clearChildren(qualityList);
  const metrics = payload.quality.metrics;
  appendMetric(qualityList, t("qm_dimensions"), `${metrics.width} × ${metrics.height}`);
  appendMetric(qualityList, t("qm_format"), metrics.format);
  appendMetric(qualityList, t("qm_gate"), payload.quality.passed ? t("qm_passed") : t("qm_rejected"));
  appendMetric(qualityList, t("qm_brightness"), metrics.mean_brightness.toFixed(1));
  appendMetric(qualityList, t("qm_contrast"), metrics.contrast.toFixed(1));
  appendMetric(qualityList, t("qm_sharpness"), metrics.sharpness.toFixed(1));

  setText("#request-id", payload.request_id);
  setText("#result-crop", payload.crop || selectedCrop);
  setText("#model-revision", payload.model.revision);
  setText(
    "#policy-summary",
    `confidence >= ${payload.policy.min_confidence.toFixed(2)} · margin >= ${payload.policy.min_margin.toFixed(2)} · temp ${payload.policy.temperature.toFixed(2)}`
  );

  resultEmpty.hidden = true;
  if (batchResult) batchResult.hidden = true;
  result.hidden = false;
  if (shouldFocus) {
    recordHistoryEntry({
      ts: new Date().toISOString(),
      mode: "single",
      crop: payload.crop || selectedCrop,
      decision: payload.decision,
      label: payload.prediction || "",
      confidence: typeof payload.confidence === "number" ? payload.confidence : null,
      count: 1,
      note: payload.decision === "accepted" ? "" : (payload.abstention_reasons || []).join("; "),
    });
    result.focus({ preventScroll: true });
    scrollOutputIntoViewOnMobile(result);
  }
}

function batchSignalSpec(signal) {
  if (signal === "healthy_consensus") return { text: t("batch_sig_healthy"), cls: "badge-ok" };
  if (signal === "symptomatic_detected") return { text: t("batch_sig_symptomatic"), cls: "badge-warn" };
  if (signal === "mixed_or_inconclusive") return { text: t("batch_sig_mixed"), cls: "badge-neutral" };
  return { text: t("batch_sig_insufficient"), cls: "badge-warn" };
}

const batchFilterButtons = document.querySelectorAll("[data-batch-filter]");
let activeBatchFilter = "all";

function renderBatchItems(items) {
  const list = document.querySelector("#batch-items");
  if (!list) return;
  clearChildren(list);
  const filtered = activeBatchFilter === "all"
    ? items
    : items.filter((item) => item.result.decision === activeBatchFilter);
  filtered.forEach((item) => {
    const row = document.createElement("div");
    row.className = "batch-row";

    const meta = document.createElement("div");
    meta.className = "batch-meta";
    const nameEl = document.createElement("strong");
    nameEl.textContent = item.filename;
    const detailEl = document.createElement("span");
    const isAcc = item.result.decision === "accepted";
    detailEl.textContent = isAcc
      ? `${diseaseLabel(item.result.prediction)} · ${percent(item.result.confidence)}`
      : `${t("abstained_prefix")} ${item.result.abstention_reasons.map(localizedReason).join(", ")}`;
    meta.append(nameEl, detailEl);

    const pill = document.createElement("span");
    pill.className = `badge ${isAcc ? "badge-ok" : "badge-warn"}`;
    pill.textContent = isAcc ? t("decision_accepted") : t("decision_abstained");

    row.append(meta, pill);
    list.appendChild(row);
  });
}

function renderBatchResult(payload, shouldFocus = true) {
  if (!batchResult) return;
  lastBatchPayload = payload;
  const summary = payload.summary;
  const spec = batchSignalSpec(summary.plot_signal);
  const badge = document.querySelector("#batch-signal-badge");
  badge.textContent = spec.text;
  badge.className = `badge ${spec.cls}`;

  setText(
    "#batch-dominant-label",
    summary.dominant_label ? diseaseLabel(summary.dominant_label) : t("needs_review")
  );
  const pctAbstain = `${(summary.abstention_rate * 100).toFixed(0)}%`;
  setText(
    "#batch-summary-copy",
    `${summary.accepted_count}/${summary.total_images} ${t("batch_accepted").toLowerCase()} · ${pctAbstain} ${t("batch_abstained").toLowerCase()} · ${payload.total_latency_ms.toFixed(0)} ms`
  );
  setText("#batch-total-val", String(summary.total_images));
  setText("#batch-accepted-val", String(summary.accepted_count));
  setText("#batch-abstained-val", String(summary.abstained_count));
  setText("#batch-symptomatic-val", String(summary.symptomatic_count));

  renderBatchItems(payload.items || []);

  resultEmpty.hidden = true;
  result.hidden = true;
  batchResult.hidden = false;
  if (shouldFocus) {
    recordHistoryEntry({
      ts: new Date().toISOString(),
      mode: "batch",
      crop: payload.crop || selectedCrop,
      decision: summary.plot_signal,
      label: summary.dominant_label || "",
      confidence: null,
      count: summary.total_images,
      note: `${summary.accepted_count}/${summary.total_images} accepted, ${summary.symptomatic_count} symptomatic`,
    });
    batchResult.focus({ preventScroll: true });
    scrollOutputIntoViewOnMobile(batchResult);
  }
}

fileInput.addEventListener("change", () => setFiles(fileInput.files));
if (cameraButton && cameraInput) {
  cameraButton.addEventListener("click", () => cameraInput.click());
  cameraInput.addEventListener("change", () => {
    if (cameraInput.files && cameraInput.files[0]) {
      setFile(cameraInput.files[0]);
    }
  });
}
resetButton.addEventListener("click", resetConsole);
["dragenter", "dragover"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.add("dragging");
  });
});
["dragleave", "drop"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.remove("dragging");
  });
});
dropZone.addEventListener("drop", (event) => {
  const dropped = Array.from(event.dataTransfer.files || []).slice(0, 10);
  if (!dropped.length) return;
  try {
    const transfer = new DataTransfer();
    dropped.forEach((f) => transfer.items.add(f));
    fileInput.files = transfer.files;
  } catch (_error) {
    // Fallback to selectedFiles state.
  }
  setFiles(dropped);
});

copyCurlButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(curlSnippet.textContent || "");
    copyCurlButton.textContent = t("btn_copied");
    setTimeout(() => {
      copyCurlButton.textContent = t("btn_copy_curl");
    }, 1800);
  } catch (_error) {
    // Clipboard unavailable; snippet remains selectable.
  }
});

async function runInspection(file) {
  if (!file) return;
  const sampleChips = document.querySelectorAll(".sample-chip");
  sampleChips.forEach((chip) => {
    chip.disabled = true;
  });
  if (cameraButton) cameraButton.disabled = true;
  inspectButton.disabled = true;
  inspectButton.setAttribute("aria-busy", "true");
  inspectButton.textContent = t("btn_inspecting");
  message.classList.add("neutral");
  message.textContent = t("msg_inspecting");
  try {
    const data = new FormData();
    data.append("file", file);
    const query = selectedCrop === "bean" ? "" : `?crop=${encodeURIComponent(selectedCrop)}`;
    const response = await fetch(`/v1/predictions${query}`, { method: "POST", body: data });
    const payload = await response.json();
    if (!response.ok) {
      const code = payload.error?.code ? ` (${payload.error.code})` : "";
      throw new Error(`${payload.error?.message || t("msg_inspect_failed")}${code}`);
    }
    message.textContent = "";
    message.classList.remove("neutral");
    renderResult(payload);
    checkReadiness();
  } catch (error) {
    message.classList.remove("neutral");
    message.textContent = error instanceof Error ? error.message : t("msg_inspect_failed");
  } finally {
    sampleChips.forEach((chip) => {
      chip.disabled = false;
    });
    if (cameraButton) cameraButton.disabled = false;
    inspectButton.disabled = false;
    inspectButton.textContent = t("btn_inspect");
    inspectButton.removeAttribute("aria-busy");
  }
}

async function runBatchInspection(files) {
  const arr = Array.from(files || []).slice(0, 10);
  if (!arr.length) return;
  const sampleChips = document.querySelectorAll(".sample-chip");
  sampleChips.forEach((chip) => { chip.disabled = true; });
  if (cameraButton) cameraButton.disabled = true;
  inspectButton.disabled = true;
  inspectButton.setAttribute("aria-busy", "true");
  inspectButton.textContent = t("btn_inspecting");
  message.classList.add("neutral");
  message.textContent = t("msg_inspecting");
  try {
    const data = new FormData();
    arr.forEach((f) => data.append("files", f));
    const query = selectedCrop === "bean" ? "" : `?crop=${encodeURIComponent(selectedCrop)}`;
    const response = await fetch(`/v1/predictions/batch${query}`, { method: "POST", body: data });
    const payload = await response.json();
    if (!response.ok) {
      const code = payload.error?.code ? ` (${payload.error.code})` : "";
      throw new Error(`${payload.error?.message || t("msg_inspect_failed")}${code}`);
    }
    message.textContent = "";
    message.classList.remove("neutral");
    renderBatchResult(payload);
    checkReadiness();
  } catch (error) {
    message.classList.remove("neutral");
    message.textContent = error instanceof Error ? error.message : t("msg_inspect_failed");
  } finally {
    sampleChips.forEach((chip) => { chip.disabled = false; });
    if (cameraButton) cameraButton.disabled = false;
    inspectButton.disabled = false;
    inspectButton.textContent =
      selectedFiles.length > 1 ? `${t("btn_inspect_batch")} (${selectedFiles.length})` : t("btn_inspect");
    inspectButton.removeAttribute("aria-busy");
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const files = selectedFiles.length ? selectedFiles : Array.from(fileInput.files || []);
  if (files.length > 1) {
    runBatchInspection(files);
  } else {
    runInspection(files[0]);
  }
});

const BATCH_SAMPLES = {
  bean: [
    ["/static/samples/accepted-angular-leaf-spot.jpg", "leaf-1-diseased.jpg"],
    ["/static/samples/abstained-ambiguous-leaf.jpg", "leaf-2-ambiguous.jpg"],
    ["/static/samples/abstained-underexposed.jpg", "leaf-3-underexposed.jpg"],
  ],
  paddy: [
    ["/static/samples/paddy-blast.jpg", "paddy-1-blast.jpg"],
    ["/static/samples/paddy-healthy.jpg", "paddy-2-healthy.jpg"],
    ["/static/samples/accepted-angular-leaf-spot.jpg", "paddy-3-ood-bean.jpg"],
  ],
};

document.querySelectorAll(".batch-sample-chip").forEach((chip) => {
  chip.addEventListener("click", async () => {
    const cropKey = chip.dataset.batchSample || "bean";
    const specs = BATCH_SAMPLES[cropKey];
    if (!specs) return;
    if (selectedCrop !== cropKey) {
      selectedCrop = cropKey;
      renderCropSelector();
    }
    try {
      const files = await Promise.all(
        specs.map(async ([url, name]) => {
          const res = await fetch(url);
          if (!res.ok) throw new Error(t("msg_sample_failed"));
          const blob = await res.blob();
          return new File([blob], name, { type: blob.type || "image/jpeg" });
        })
      );
      setFiles(files, chip);
      await runBatchInspection(files);
    } catch (error) {
      message.classList.remove("neutral");
      message.textContent = error instanceof Error ? error.message : t("msg_sample_failed");
    }
  });
});

document.querySelectorAll(".sample-chip").forEach((chip) => {
  chip.addEventListener("click", async () => {
    const sampleUrl = chip.dataset.sample;
    const filename = chip.dataset.filename || "sample.jpg";
    const chipCrop = chip.dataset.crop || "bean";
    if (!sampleUrl) return;
    if (selectedCrop !== chipCrop) {
      selectedCrop = chipCrop;
      renderCropSelector();
    }
    try {
      const response = await fetch(sampleUrl);
      if (!response.ok) throw new Error(t("msg_sample_failed"));
      const blob = await response.blob();
      const sampleFile = new File([blob], filename, { type: blob.type || "image/jpeg" });
      try {
        const transfer = new DataTransfer();
        transfer.items.add(sampleFile);
        fileInput.files = transfer.files;
      } catch (_error) {
        // Fallback to selectedFile state.
      }
      setFile(sampleFile, chip);
      await runInspection(sampleFile);
    } catch (error) {
      message.classList.remove("neutral");
      message.textContent = error instanceof Error ? error.message : t("msg_sample_failed");
    }
  });
});

function renderSuitability(payload, shouldFocus = true) {
  lastSuitabilityPayload = payload;
  const accepted = payload.decision === "accepted";
  const badge = document.querySelector("#suit-decision-badge");
  badge.textContent = accepted ? t("decision_accepted") : t("decision_abstained");
  badge.className = `badge ${accepted ? "badge-ok" : "badge-warn"}`;

  const zoneText = accepted
    ? currentLang === "id"
      ? ZONE_LABELS_ID[payload.agro_zone] || titleCase(payload.agro_zone)
      : `${titleCase(payload.agro_zone)} ${t("suit_zone_suffix")}`
    : t("suit_oob");
  setText("#suit-zone-label", zoneText);
  setText(
    "#suit-summary-copy",
    accepted
      ? `${payload.recommendations.length} ${t("suit_ranked_suffix")}`
      : `${t("abstained_prefix")} ${payload.abstention_reasons.map(localizedReason).join(", ")}.`
  );

  const env = payload.environment || {};
  setText(
    "#suit-env-elev",
    env.elevation_m !== null && env.elevation_m !== undefined
      ? `${Number(env.elevation_m).toLocaleString(currentLang === "id" ? "id-ID" : "en-US")} m`
      : "—"
  );
  setText(
    "#suit-env-rain",
    env.recent_14d_rainfall_mm !== null && env.recent_14d_rainfall_mm !== undefined
      ? `${env.recent_14d_rainfall_mm.toFixed(1)} mm`
      : "—"
  );
  const seasonText = env.season
    ? currentLang === "id"
      ? SEASON_LABELS_ID[env.season] || titleCase(env.season)
      : titleCase(env.season)
    : "—";
  setText("#suit-env-season", seasonText);
  const fieldMap = FIELD_LABELS[currentLang] || FIELD_LABELS.en;
  const drainLabel = fieldMap[suitDrainage.value] || titleCase(suitDrainage.value);
  const waterLabel = fieldMap[suitWater.value] || titleCase(suitWater.value);
  setText("#suit-env-field", `${drainLabel} · ${waterLabel}`);

  const srcMap = SOURCE_LABELS[currentLang] || SOURCE_LABELS.en;
  const srcText = env.elevation_source ? srcMap[env.elevation_source] || titleCase(env.elevation_source) : "";
  setText(
    "#suit-provenance",
    srcText ? `${t("suit_provenance_prefix")} ${srcText}.` : ""
  );

  const recBlock = document.querySelector("#suit-rec-block");
  const recList = document.querySelector("#suit-rec-list");
  clearChildren(recList);

  if (accepted && Array.isArray(payload.recommendations)) {
    recBlock.hidden = false;
    payload.recommendations.forEach((item, index) => {
      const card = document.createElement("div");
      card.className = "rec-item";

      const top = document.createElement("div");
      top.className = "rec-top";

      const heading = document.createElement("div");
      heading.className = "rec-heading";

      const rank = document.createElement("span");
      rank.className = "rec-rank";
      rank.textContent = `#${index + 1}`;

      const title = document.createElement("span");
      title.className = "rec-title";
      title.textContent = `${item.local_name} (${item.english_name})`;

      heading.append(rank, title);

      const scorePct = Math.round(item.score * 100);
      const tier = document.createElement("span");
      const tierClass =
        item.suitability_tier === "high"
          ? "badge-ok"
          : item.suitability_tier === "moderate"
            ? "badge-warn"
            : "badge-neutral";
      tier.className = `badge ${tierClass}`;
      const tierWord =
        currentLang === "id"
          ? TIER_LABELS_ID[item.suitability_tier] || titleCase(item.suitability_tier)
          : titleCase(item.suitability_tier);
      tier.textContent = `${tierWord} · ${scorePct}%`;

      top.append(heading, tier);

      const bar = document.createElement("div");
      bar.className = "rec-bar";
      const barFill = document.createElement("div");
      barFill.className = `rec-bar-fill ${item.suitability_tier}`;
      barFill.style.width = `${Math.max(4, Math.min(100, scorePct))}%`;
      bar.appendChild(barFill);

      const notes = document.createElement("p");
      notes.className = "rec-notes";
      notes.textContent = item.planting_notes;

      card.append(top, bar, notes);

      if (Array.isArray(item.risk_factors) && item.risk_factors.length > 0) {
        const risks = document.createElement("div");
        risks.className = "rec-risks";
        item.risk_factors.forEach((code) => {
          const pill = document.createElement("span");
          pill.className = "risk-pill";
          pill.textContent = humanRisk(code);
          risks.appendChild(pill);
        });
        card.appendChild(risks);
      }

      if (item.leafsentry_triage_supported) {
        const footer = document.createElement("div");
        footer.className = "rec-footer";

        const tag = document.createElement("span");
        tag.className = "rec-triage-tag";
        tag.textContent = t("suit_triage_avail");

        const action = document.createElement("button");
        action.type = "button";
        action.className = "rec-action";
        action.textContent = t("suit_open_triage");
        action.addEventListener("click", () => {
          selectedCrop = item.crop_id === "padi_sawah" ? "paddy" : "bean";
          renderCropSelector();
          activateMode("triage");
          window.scrollTo({ top: 0, behavior: "smooth" });
        });

        footer.append(tag, action);
        card.appendChild(footer);
      }

      recList.appendChild(card);
    });
  } else {
    recBlock.hidden = true;
  }

  setText("#suit-disclaimer", payload.disclaimer || "");
  suitEmpty.hidden = true;
  suitResult.hidden = false;
  if (shouldFocus) {
    const topRec = accepted && Array.isArray(payload.recommendations) && payload.recommendations.length
      ? payload.recommendations[0]
      : null;
    recordHistoryEntry({
      ts: new Date().toISOString(),
      mode: "suitability",
      crop: topRec ? `${topRec.local_name}` : (payload.agro_zone || "site"),
      decision: payload.decision,
      label: topRec ? `${topRec.local_name} (${Math.round(topRec.score * 100)}%)` : "",
      confidence: topRec ? topRec.score : null,
      count: 1,
      note: `${suitLat.value},${suitLon.value} · ${env.elevation_m ?? "?"}m`,
    });
    suitResult.focus({ preventScroll: true });
    scrollOutputIntoViewOnMobile(suitResult);
  }
}

async function runSuitability() {
  suitSubmit.disabled = true;
  suitSubmit.setAttribute("aria-busy", "true");
  suitSubmit.textContent = t("btn_screening");
  suitMessage.classList.add("neutral");
  suitMessage.textContent = t("suit_resolving");

  try {
    const body = {
      latitude: Number(suitLat.value),
      longitude: Number(suitLon.value),
      auto_lookup: Boolean(suitAuto.checked),
      soil_drainage: suitDrainage.value,
      water_access: suitWater.value,
    };
    if (suitElev.value.trim() !== "") {
      body.elevation_m = Number(suitElev.value);
    }
    if (suitSeason.value) {
      body.season = suitSeason.value;
    }

    const response = await fetch("/v1/suitability", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error?.message || `${t("suit_failed")} (HTTP ${response.status}).`);
    }
    suitMessage.textContent = "";
    suitMessage.classList.remove("neutral");
    renderSuitability(payload);
  } catch (error) {
    suitMessage.classList.remove("neutral");
    suitMessage.textContent = error instanceof Error ? error.message : t("suit_failed");
  } finally {
    suitSubmit.disabled = false;
    suitSubmit.textContent = t("btn_screen");
    suitSubmit.removeAttribute("aria-busy");
  }
}

suitForm.addEventListener("submit", (event) => {
  event.preventDefault();
  runSuitability();
});

function selectLocationPreset(lat, lon, activeEl) {
  document.querySelectorAll(".preset-chip").forEach((el) => el.classList.remove("active"));
  if (activeEl) activeEl.classList.add("active");
  suitLat.value = lat;
  suitLon.value = lon;
  suitAuto.checked = true;
  suitElev.value = "";
  suitSeason.value = "";
  runSuitability();
}

document.querySelectorAll(".preset-chip").forEach((chip) => {
  chip.addEventListener("click", () => selectLocationPreset(chip.dataset.lat, chip.dataset.lon, chip));
});

if (oobPreset) {
  oobPreset.addEventListener("click", () => selectLocationPreset(oobPreset.dataset.lat, oobPreset.dataset.lon, null));
}

geoButton.addEventListener("click", () => {
  if (!navigator.geolocation) {
    suitMessage.classList.remove("neutral");
    suitMessage.textContent = t("geo_unsupported");
    return;
  }
  suitMessage.classList.add("neutral");
  suitMessage.textContent = t("geo_requesting");
  navigator.geolocation.getCurrentPosition(
    (pos) => selectLocationPreset(pos.coords.latitude.toFixed(4), pos.coords.longitude.toFixed(4), null),
    (err) => {
      suitMessage.classList.remove("neutral");
      suitMessage.textContent = `${t("geo_failed")} (${err.message}).`;
    },
    { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 }
  );
});

function renderReadinessLabel() {
  if (lastReadinessState.kind === "ready") {
    const suffix = lastReadinessState.shortRev ? ` · ${lastReadinessState.shortRev}` : "";
    setText("#model-state-text", `${t("status_ready")}${suffix}`);
  } else if (lastReadinessState.kind === "standby") {
    setText("#model-state-text", t("status_standby"));
  } else if (lastReadinessState.kind === "unavailable") {
    setText("#model-state-text", t("status_unavailable"));
  }
}

async function checkReadiness() {
  const state = document.querySelector("#model-state");
  try {
    const response = await fetch("/health/ready", { headers: { Accept: "application/json" } });
    const payload = await response.json();
    const isReady = response.ok;
    const isStandby = !isReady && payload && payload.status === "not_ready";
    state.classList.toggle("ready", isReady);
    state.classList.toggle("standby", isStandby);
    state.classList.toggle("unavailable", !isReady && !isStandby);
    const shortRev = payload.model && payload.model.revision ? payload.model.revision.slice(0, 8) : "";
    lastReadinessState = {
      kind: isReady ? "ready" : isStandby ? "standby" : "unavailable",
      shortRev,
    };
    renderReadinessLabel();
    if (payload.model && payload.model.revision) {
      state.title = `${payload.model.id} @ ${payload.model.revision}`;
    }
  } catch (_error) {
    state.classList.remove("ready", "standby");
    state.classList.add("unavailable");
    lastReadinessState = { kind: "unavailable", shortRev: "" };
    renderReadinessLabel();
  }
}

function downloadJsonReport(prefix, payload) {
  if (!payload) return;
  const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
  const blob = new Blob([JSON.stringify(payload, null, 2) + "\n"], {
    type: "application/json;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `leafsentry-${prefix}-${stamp}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const exportTriageJsonButton = document.querySelector("#export-triage-json");
const printTriageReportButton = document.querySelector("#print-triage-report");
const exportBatchCsvButton = document.querySelector("#export-batch-csv");
const exportBatchJsonButton = document.querySelector("#export-batch-json");
const printBatchReportButton = document.querySelector("#print-batch-report");
const exportSuitCsvButton = document.querySelector("#export-suit-csv");
const exportSuitJsonButton = document.querySelector("#export-suit-json");
const copySuitLinkButton = document.querySelector("#copy-suit-link");
const printSuitReportButton = document.querySelector("#print-suit-report");

if (exportTriageJsonButton) {
  exportTriageJsonButton.addEventListener("click", () => {
    downloadJsonReport(`triage-${selectedCrop}`, lastPredictionPayload);
  });
}
if (printTriageReportButton) {
  printTriageReportButton.addEventListener("click", () => window.print());
}
if (exportBatchJsonButton) {
  exportBatchJsonButton.addEventListener("click", () => {
    downloadJsonReport(`batch-${selectedCrop}`, lastBatchPayload);
  });
}
if (printBatchReportButton) {
  printBatchReportButton.addEventListener("click", () => window.print());
}
if (exportSuitJsonButton) {
  exportSuitJsonButton.addEventListener("click", () => {
    downloadJsonReport("suitability", lastSuitabilityPayload);
  });
}
if (printSuitReportButton) {
  printSuitReportButton.addEventListener("click", () => window.print());
}

const HISTORY_STORAGE_KEY = "leafsentry.fieldLog.v1";
const HISTORY_MAX_ENTRIES = 25;
const historyPanel = document.querySelector("#history-panel");
const historyList = document.querySelector("#history-list");
const exportHistoryCsvButton = document.querySelector("#export-history-csv");
const clearHistoryButton = document.querySelector("#clear-history");

function readHistoryLog() {
  try {
    const raw = window.localStorage.getItem(HISTORY_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.slice(0, HISTORY_MAX_ENTRIES) : [];
  } catch (_error) {
    return [];
  }
}

function writeHistoryLog(entries) {
  try {
    window.localStorage.setItem(
      HISTORY_STORAGE_KEY,
      JSON.stringify(entries.slice(0, HISTORY_MAX_ENTRIES))
    );
  } catch (_error) {
    // Ignore storage quota or private-mode failures.
  }
}

function recordHistoryEntry(entry) {
  const entries = readHistoryLog();
  entries.unshift(entry);
  writeHistoryLog(entries);
  renderHistoryPanel();
}

const historyFilterButtons = document.querySelectorAll("[data-history-filter]");
let activeHistoryFilter = "all";

function filterHistoryEntries(entries) {
  if (activeHistoryFilter === "all") return entries;
  return entries.filter((entry) => (entry.mode || "single") === activeHistoryFilter);
}

function renderHistoryPanel() {
  if (!historyPanel || !historyList) return;
  const allEntries = readHistoryLog();
  clearChildren(historyList);
  if (!allEntries.length) {
    historyPanel.hidden = true;
    return;
  }
  historyPanel.hidden = false;
  const entries = filterHistoryEntries(allEntries);
  entries.slice(0, 10).forEach((entry) => {
    const row = document.createElement("div");
    row.className = "batch-row";

    const meta = document.createElement("div");
    meta.className = "batch-meta";
    const heading = document.createElement("strong");
    const modeText = entry.mode === "batch"
      ? `${t("history_mode_batch")} (${entry.count || 0})`
      : entry.mode === "suitability"
        ? t("history_mode_suitability")
        : t("history_mode_single");
    const outcomeText = entry.mode === "suitability"
      ? (entry.label || t("suit_oob"))
      : (entry.label ? diseaseLabel(entry.label) : t("needs_review"));
    const subjectText = entry.mode === "suitability"
      ? (entry.crop || "")
      : cropDisplayName(entry.crop || "bean");
    heading.textContent = entry.mode === "suitability"
      ? `${modeText} · ${outcomeText}`
      : `${modeText} · ${subjectText} · ${outcomeText}`;

    const detail = document.createElement("span");
    const timeStr = entry.ts ? entry.ts.replace("T", " ").slice(0, 16) + " UTC" : "";
    const metric = entry.mode === "single" && typeof entry.confidence === "number"
      ? percent(entry.confidence)
      : entry.note || "";
    detail.textContent = metric ? `${timeStr} · ${metric}` : timeStr;
    meta.append(heading, detail);

    const pill = document.createElement("span");
    const isOk = entry.decision === "accepted" || entry.decision === "healthy_consensus";
    pill.className = `badge ${isOk ? "badge-ok" : "badge-warn"}`;
    pill.textContent = entry.mode === "batch"
      ? batchSignalSpec(entry.decision).text
      : isOk ? t("decision_accepted") : t("decision_abstained");

    row.append(meta, pill);
    historyList.appendChild(row);
  });
}

function csvSafeCell(value) {
  const raw = String(value ?? "");
  const safe = /^[=+\-@\t\r]/.test(raw) ? `'${raw}` : raw;
  return `"${safe.replace(/"/g, '""')}"`;
}

function exportHistoryCsv() {
  const entries = filterHistoryEntries(readHistoryLog());
  if (!entries.length) return;
  const header = ["Timestamp (UTC)", "Mode", "Crop", "Photos", "Outcome", "Label", "Confidence", "Notes"];
  const rows = [header.map(csvSafeCell).join(",")];
  entries.forEach((e) => {
    rows.push([
      e.ts || "",
      e.mode || "",
      e.crop || "",
      e.count ?? 1,
      e.decision || "",
      e.label || "",
      typeof e.confidence === "number" ? e.confidence.toFixed(4) : "",
      e.note || "",
    ].map(csvSafeCell).join(","));
  });
  const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
  const blob = new Blob(["\ufeff" + rows.join("\r\n") + "\r\n"], {
    type: "text/csv;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `leafsentry-field-log-${stamp}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function exportSuitabilityCsv() {
  if (!lastSuitabilityPayload) return;
  const env = lastSuitabilityPayload.environment || {};
  const recs = Array.isArray(lastSuitabilityPayload.recommendations)
    ? lastSuitabilityPayload.recommendations
    : [];
  const header = [
    "Rank", "Local Name", "English Name", "Score", "Tier",
    "Agro Zone", "Elevation (m)", "14d Rainfall (mm)", "Season", "Drainage", "Water Access",
  ];
  const rows = [header.map(csvSafeCell).join(",")];
  recs.forEach((item, idx) => {
    rows.push([
      idx + 1,
      item.local_name || "",
      item.english_name || "",
      typeof item.score === "number" ? item.score.toFixed(4) : "",
      item.suitability_tier || "",
      lastSuitabilityPayload.agro_zone || "",
      env.elevation_m ?? "",
      env.recent_14d_rainfall_mm ?? "",
      env.season || "",
      suitDrainage.value || "",
      suitWater.value || "",
    ].map(csvSafeCell).join(","));
  });
  const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
  const blob = new Blob(["\ufeff" + rows.join("\r\n") + "\r\n"], {
    type: "text/csv;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `leafsentry-suitability-${stamp}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function buildSuitabilityShareUrl() {
  const params = new URLSearchParams();
  params.set("lat", suitLat.value);
  params.set("lon", suitLon.value);
  params.set("drainage", suitDrainage.value);
  params.set("water", suitWater.value);
  if (suitElev.value.trim() !== "") params.set("elev", suitElev.value.trim());
  if (suitSeason.value) params.set("season", suitSeason.value);
  return `${window.location.origin}${window.location.pathname}#suitability?${params.toString()}`;
}

function exportBatchCsv() {
  if (!lastBatchPayload) return;
  const header = [
    "Index", "Filename", "Crop", "Decision", "Prediction",
    "Confidence", "Top-2 Margin", "Entropy", "Abstention Reasons", "Plot Signal",
  ];
  const plotSignal = lastBatchPayload.summary?.plot_signal || "";
  const crop = lastBatchPayload.crop || selectedCrop;
  const rows = [header.map(csvSafeCell).join(",")];
  (lastBatchPayload.items || []).forEach((item) => {
    const r = item.result || {};
    rows.push([
      (item.index ?? 0) + 1,
      item.filename || "",
      crop,
      r.decision || "",
      r.prediction || "",
      typeof r.confidence === "number" ? r.confidence.toFixed(4) : "",
      typeof r.margin === "number" ? r.margin.toFixed(4) : "",
      typeof r.entropy === "number" ? r.entropy.toFixed(4) : "",
      Array.isArray(r.abstention_reasons) ? r.abstention_reasons.join("; ") : "",
      plotSignal,
    ].map(csvSafeCell).join(","));
  });
  const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
  const blob = new Blob(["\ufeff" + rows.join("\r\n") + "\r\n"], {
    type: "text/csv;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `leafsentry-batch-${crop}-${stamp}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

if (exportBatchCsvButton) {
  exportBatchCsvButton.addEventListener("click", exportBatchCsv);
}

if (exportSuitCsvButton) {
  exportSuitCsvButton.addEventListener("click", exportSuitabilityCsv);
}
if (copySuitLinkButton) {
  copySuitLinkButton.addEventListener("click", async () => {
    const shareUrl = buildSuitabilityShareUrl();
    try {
      await navigator.clipboard.writeText(shareUrl);
    } catch (_error) {
      window.location.hash = shareUrl.slice(shareUrl.indexOf("#"));
    }
    copySuitLinkButton.textContent = t("btn_link_copied");
    window.setTimeout(() => {
      copySuitLinkButton.textContent = t("btn_copy_link");
    }, 1800);
  });
}

if (exportHistoryCsvButton) {
  exportHistoryCsvButton.addEventListener("click", exportHistoryCsv);
}
if (clearHistoryButton) {
  clearHistoryButton.addEventListener("click", () => {
    writeHistoryLog([]);
    renderHistoryPanel();
  });
}

let autoRunSuitabilityFromUrl = false;
if (window.location.hash.startsWith("#suitability")) {
  activateMode("suitability");
  const qIdx = window.location.hash.indexOf("?");
  if (qIdx !== -1) {
    const params = new URLSearchParams(window.location.hash.slice(qIdx + 1));
    const lat = Number(params.get("lat"));
    const lon = Number(params.get("lon"));
    if (Number.isFinite(lat) && Number.isFinite(lon)) {
      suitLat.value = String(lat);
      suitLon.value = String(lon);
      const drain = params.get("drainage");
      if (drain && ["moderate", "well_drained", "poor"].includes(drain)) {
        suitDrainage.value = drain;
      }
      const water = params.get("water");
      if (water && ["rainfed", "irrigated"].includes(water)) {
        suitWater.value = water;
      }
      const elev = params.get("elev");
      if (elev && Number.isFinite(Number(elev))) {
        suitElev.value = elev;
      }
      const season = params.get("season");
      if (season && ["wet", "transition", "dry"].includes(season)) {
        suitSeason.value = season;
      }
      autoRunSuitabilityFromUrl = true;
    }
  }
}
const cropCatalogList = document.querySelector("#crop-catalog-list");
const cropCatalogTitle = document.querySelector("#crop-catalog-title");
const cropCatalogFilterButtons = document.querySelectorAll("[data-catalog-filter]");
let suitabilityCropCatalog = [];
let activeCatalogFilter = "all";

function matchesCatalogFilter(crop) {
  if (activeCatalogFilter === "all") return true;
  if (activeCatalogFilter === "triage") return Boolean(crop.leafsentry_triage_supported);
  const minM = Number(crop.optimal_elevation_min_m || 0);
  const maxM = Number(crop.optimal_elevation_max_m || 0);
  if (activeCatalogFilter === "lowland") return minM <= 400;
  if (activeCatalogFilter === "midland") return minM <= 900 && maxM >= 400;
  if (activeCatalogFilter === "highland") return maxM >= 900;
  return true;
}

function renderCropCatalog() {
  if (!cropCatalogList) return;
  if (cropCatalogTitle) {
    cropCatalogTitle.textContent = suitabilityCropCatalog.length
      ? `${t("catalog_title")} (${suitabilityCropCatalog.length} ${t("catalog_profiles_unit")})`
      : t("catalog_title");
  }
  clearChildren(cropCatalogList);
  if (!suitabilityCropCatalog.length) return;
  const fieldMap = FIELD_LABELS[currentLang] || FIELD_LABELS.en;
  suitabilityCropCatalog.filter(matchesCatalogFilter).forEach((crop) => {
    const card = document.createElement("div");
    card.className = "catalog-card";

    const top = document.createElement("div");
    top.className = "catalog-card-head";
    const nameEl = document.createElement("strong");
    nameEl.textContent = `${crop.local_name} (${crop.english_name})`;
    top.appendChild(nameEl);
    if (crop.leafsentry_triage_supported) {
      const badge = document.createElement("span");
      badge.className = "badge badge-ok";
      badge.textContent = t("catalog_triage_badge");
      top.appendChild(badge);
    }

    const elevEl = document.createElement("div");
    elevEl.className = "catalog-meta";
    const minM = Number(crop.optimal_elevation_min_m).toLocaleString(currentLang === "id" ? "id-ID" : "en-US");
    const maxM = Number(crop.optimal_elevation_max_m).toLocaleString(currentLang === "id" ? "id-ID" : "en-US");
    elevEl.textContent = `${t("env_elev")}: ${minM}–${maxM} m`;

    const seasonNames = (crop.preferred_seasons || []).map((s) =>
      currentLang === "id" ? SEASON_LABELS_ID[s] || titleCase(s) : titleCase(s)
    );
    const drainNames = (crop.preferred_drainage || []).map((d) => fieldMap[d] || titleCase(d));
    const prefEl = document.createElement("div");
    prefEl.className = "catalog-meta";
    prefEl.textContent = `${seasonNames.join(", ")} · ${drainNames.join(", ")}`;

    card.append(top, elevEl, prefEl);
    cropCatalogList.appendChild(card);
  });
}

async function loadSuitabilityCatalog() {
  if (!cropCatalogList) return;
  try {
    const response = await fetch("/v1/suitability/crops", { headers: { Accept: "application/json" } });
    if (!response.ok) return;
    const payload = await response.json();
    if (Array.isArray(payload.crops)) {
      suitabilityCropCatalog = payload.crops;
      renderCropCatalog();
    }
  } catch (_error) {
    // Catalog stays silently empty on transient network errors.
  }
}

cropCatalogFilterButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    activeCatalogFilter = btn.dataset.catalogFilter || "all";
    cropCatalogFilterButtons.forEach((b) => b.classList.toggle("active", b === btn));
    renderCropCatalog();
  });
});

const suitCurlSnippet = document.querySelector("#suit-curl-snippet");
const copySuitCurlButton = document.querySelector("#copy-suit-curl");
const suitGpsButton = document.querySelector("#btn-suit-gps");

function buildSuitabilityPayload() {
  const body = {
    latitude: Number(suitLat.value),
    longitude: Number(suitLon.value),
    auto_lookup: Boolean(suitAuto.checked),
    soil_drainage: suitDrainage.value,
    water_access: suitWater.value,
  };
  if (suitElev.value.trim() !== "") body.elevation_m = Number(suitElev.value);
  if (suitSeason.value) body.season = suitSeason.value;
  return body;
}

function updateSuitabilityCurlSnippet() {
  if (!suitCurlSnippet) return;
  const origin = window.location.origin.startsWith("http")
    ? window.location.origin
    : "https://leafsentry.syd.my.id";
  const payload = JSON.stringify(buildSuitabilityPayload());
  suitCurlSnippet.textContent = `curl -s -X POST ${origin}/v1/suitability -H 'Content-Type: application/json' -d '${payload}'`;
}

[suitLat, suitLon, suitDrainage, suitWater, suitAuto, suitElev, suitSeason].forEach((el) => {
  if (!el) return;
  el.addEventListener("change", updateSuitabilityCurlSnippet);
  el.addEventListener("input", updateSuitabilityCurlSnippet);
});
document.querySelectorAll(".preset-chip[data-lat]").forEach((btn) => {
  btn.addEventListener("click", () => {
    window.setTimeout(updateSuitabilityCurlSnippet, 0);
  });
});
if (suitGpsButton) {
  suitGpsButton.addEventListener("click", () => {
    if (!navigator.geolocation) {
      if (suitMessage) suitMessage.textContent = t("gps_unsupported");
      return;
    }
    if (suitMessage) suitMessage.textContent = t("gps_locating");
    suitGpsButton.disabled = true;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        suitGpsButton.disabled = false;
        suitLat.value = pos.coords.latitude.toFixed(4);
        suitLon.value = pos.coords.longitude.toFixed(4);
        if (suitElev) suitElev.value = "";
        updateSuitabilityCurlSnippet();
        if (suitMessage) suitMessage.textContent = t("gps_ready");
      },
      () => {
        suitGpsButton.disabled = false;
        if (suitMessage) suitMessage.textContent = t("gps_denied");
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 60000 }
    );
  });
}
if (copySuitCurlButton && suitCurlSnippet) {
  copySuitCurlButton.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(suitCurlSnippet.textContent || "");
      copySuitCurlButton.textContent = t("btn_copied");
      window.setTimeout(() => {
        copySuitCurlButton.textContent = t("btn_copy_curl");
      }, 1500);
    } catch (_error) {
      // Ignore clipboard permission denial.
    }
  });
}

historyFilterButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    activeHistoryFilter = btn.dataset.historyFilter || "all";
    historyFilterButtons.forEach((b) => b.classList.toggle("active", b === btn));
    renderHistoryPanel();
  });
});

batchFilterButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    activeBatchFilter = btn.dataset.batchFilter || "all";
    batchFilterButtons.forEach((b) => b.classList.toggle("active", b === btn));
    if (lastBatchPayload) renderBatchItems(lastBatchPayload.items || []);
  });
});

document.addEventListener("keydown", (event) => {
  if (!event.altKey || event.ctrlKey || event.metaKey) return;
  if (event.key === "1") {
    event.preventDefault();
    setActiveTab("triage");
  } else if (event.key === "2") {
    event.preventDefault();
    setActiveTab("suitability");
  }
});

applyLanguage(currentLang, false);
renderHistoryPanel();
updateSuitabilityCurlSnippet();
loadCropRegistry();
loadSuitabilityCatalog();
checkReadiness();
if (autoRunSuitabilityFromUrl) {
  runSuitability();
}
