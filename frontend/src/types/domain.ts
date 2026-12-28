import type { ConstructionStage } from "@/lib/stages";

export type { ConstructionStage };

export type UserRole = "admin" | "user";
export type UsageType = "RESIDENCIAL" | "COMERCIAL" | "REFORMA";
export type SurfaceType = "AMBIENTE" | "MURO";
export type BlockType =
  | "CERAMICO_9x19x19"
  | "CERAMICO_14x19x19"
  | "CONCRETO_14x19x39"
  | "TIJOLO_MACICO";
export type MortarMix = "1:3" | "1:4" | "1:6" | "1:2:8" | "1:1:6";
export type LayingPattern = "RETO" | "DIAGONAL";
export type AdhesiveType = "AC-I" | "AC-II" | "AC-III";
export type PuttyType = "NENHUMA" | "MASSA_CORRIDA" | "MASSA_ACRILICA";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  totp_enabled: boolean;
}

export interface UserAdminItem extends UserProfile {
  created_at: string;
}

/** Responsável por esta instância e versão dos termos: vazio quando não configurado */
export interface LegalMetadata {
  legal_operator_name: string;
  legal_contact_email: string;
  legal_contact_url: string;
  legal_document: string;
  legal_version: string;
}

export interface PublicAuthConfig extends LegalMetadata {
  allow_public_registration: boolean;
  public_calculator_enabled: boolean;
}

export interface PublicLegal extends LegalMetadata {
  /** Texto puro; `null` quando vale o texto padrão da página */
  terms_body: string | null;
  privacy_body: string | null;
  has_custom_terms: boolean;
  has_custom_privacy: boolean;
}

export type LegalField =
  | "operator_name"
  | "contact_email"
  | "contact_url"
  | "document"
  | "version"
  | "terms_body"
  | "privacy_body";

export interface LegalSettings {
  saved: Record<LegalField, string | null>;
  /** Valores do ambiente do servidor, usados quando o campo está vazio */
  defaults: Record<"operator_name" | "contact_email" | "document" | "version", string>;
  effective: LegalMetadata;
  updated_at: string | null;
  open_source_preset: Record<"operator_name" | "document" | "terms_body" | "privacy_body", string>;
}

/** Cadastro público: a escolha do painel ou, sem ela (`saved` nulo), o valor do servidor */
export interface RegistrationSettings {
  effective: boolean;
  saved: boolean | null;
  server_default: boolean;
  updated_at: string | null;
}

export interface AuthResponse {
  requires_2fa: boolean;
  temp_token: string | null;
  access_token: string | null;
  token_type: string;
  user: UserProfile | null;
}

/** Identidade no PDF: textos vazios significam "não informado" */
export interface BrandingPayload {
  company_name: string | null;
  phone: string | null;
  email: string | null;
  website: string | null;
  registration: string | null;
}

export interface Branding extends BrandingPayload {
  has_logo: boolean;
  logo_updated_at: string | null;
}

export interface TwoFactorSetupResponse {
  secret: string;
  otpauth_url: string;
  qr_svg: string;
}

export interface SmtpSettings {
  host: string;
  port: number;
  username: string;
  has_password: boolean;
  from_email: string;
  use_tls: boolean;
}

export interface MasonryConfig {
  enabled: boolean;
  block_type: BlockType;
  mortar_mix: MortarMix;
  loss_pct: number;
}

export interface PlasterLayerConfig {
  enabled: boolean;
  thickness_mm: number;
  mix: MortarMix;
  faces: number;
}

export interface ScreedConfig extends PlasterLayerConfig {
  /** Espessura média extra, para nivelar a base. */
  leveling_mm: number;
  /** null: segue a perda geral do módulo. */
  loss_pct: number | null;
}

export interface PlasterConfig {
  enabled: boolean;
  chapisco: PlasterLayerConfig;
  reboco: PlasterLayerConfig;
  contrapiso: ScreedConfig;
  loss_pct: number;
}

export interface TilingConfig {
  enabled: boolean;
  floor_enabled: boolean;
  wall_enabled: boolean;
  wall_tile_height_m: number | null;
  laying_pattern: LayingPattern;
  loss_pct: number | null;
  box_area_m2: number;
  wall_box_area_m2?: number | null;
  floor_reserve_boxes?: number;
  wall_reserve_boxes?: number;
  adhesive_type: AdhesiveType;
  adhesive_consumption_kg_m2: number;
  grout_consumption_kg_m2: number;
}

export interface PaintingConfig {
  enabled: boolean;
  include_walls: boolean;
  include_ceiling: boolean;
  wall_faces: number;
  coats: number;
  include_sealer: boolean;
  sealer_yield_m2_per_l: number;
  putty_type: PuttyType;
  putty_consumption_kg_m2: number;
  paint_yield_m2_per_l: number;
  loss_pct: number;
}

export type OpeningKind = "porta" | "janela";
/** Como na planta: as duas primeiras seguem a largura, as duas seguintes o comprimento; FRONTAL, no muro. */
export type OpeningWall = "SUPERIOR" | "INFERIOR" | "ESQUERDA" | "DIREITA" | "FRONTAL";
export type DoorType = "ABRIR" | "ABRIR_DUPLA" | "CORRER";
/** Ponta da parede: INICIO é a esquerda ou a de cima; FIM, a direita ou a de baixo. */
export type DoorSide = "INICIO" | "FIM";
export type DoorSwing = "DENTRO" | "FORA";
export type BaseboardUnit = "BARRA" | "METRO";
export type PieceUnit = "UN" | "METRO";

export interface Opening {
  kind: OpeningKind;
  width_m: number;
  height_m: number;
  quantity: number;
  label: string;
  /** Só para a prévia 2D, sem efeito nos cálculos. */
  wall?: OpeningWall | null;
  /** Do canto esquerdo ou superior da parede até o vão, com quantidade 1. */
  offset_m?: number | null;
  /** Só em portas e só para a prévia 2D. Sem valor, vale o desenho automático de `doorStyle()`. */
  door_type?: DoorType | null;
  /** Lado das dobradiças ou, na porta de correr, para onde a folha corre. */
  door_side?: DoorSide | null;
  door_swing?: DoorSwing | null;
}

export interface FinishesConfig {
  enabled: boolean;
  baseboard: {
    enabled: boolean;
    unit: BaseboardUnit;
    bar_length_m: number;
    height_cm: number;
    /** Só vale quando a lista de vãos não tem portas. */
    doors_width_m: number;
    loss_pct: number;
  };
  threshold: {
    enabled: boolean;
    unit: PieceUnit;
    /** Quantidade e comprimento só valem quando a lista de vãos não tem portas. */
    quantity: number;
    width_m: number;
    depth_cm: number;
    loss_pct: number;
  };
  sill: {
    enabled: boolean;
    unit: PieceUnit;
    /** Quanto o peitoril passa da janela, de cada lado. */
    side_m: number;
    depth_cm: number;
    loss_pct: number;
  };
}

export type WaterproofingSystem = "ARGAMASSA_POLIMERICA" | "MANTA_ASFALTICA" | "MEMBRANA_ACRILICA";

export interface CoatingConfig {
  consumption_kg_m2: number;
  package_kg: number;
  loss_pct: number;
}

export interface WaterproofingConfig {
  enabled: boolean;
  /** Cada sistema guarda os próprios números; só o escolhido é calculado. */
  system: WaterproofingSystem;
  upturn_enabled: boolean;
  upturn_height_m: number;
  /** Só vale quando a lista de vãos não tem portas. */
  doors_width_m: number;
  extra_area_m2: number;
  reinforcement_enabled: boolean;
  /** Faixa no encontro do piso com as paredes. */
  reinforcement_width_m: number;
  /** Ralos, cantos e outros pontos. */
  reinforcement_extra_m2: number;
  reinforcement_roll_m2: number;
  reinforcement_loss_pct: number;
  polymer: CoatingConfig;
  acrylic: CoatingConfig;
  sheet: {
    roll_area_m2: number;
    /** Faz parte do sistema: o ajuste global de perda não a substitui. */
    overlap_pct: number;
    loss_pct: number;
    primer: boolean;
    primer_l_m2: number;
  };
  protection: {
    enabled: boolean;
    thickness_mm: number;
    mix: "1:3" | "1:4";
    loss_pct: number;
  };
}

export type BoardType = "ST" | "RU" | "RF";
export type BoardSize = "120x180" | "120x240";
export type PerimeterProfile = "TABICA" | "CANTONEIRA";
export type InsulationType = "VIDRO" | "PET" | "ROCHA";

/** Lã termoacústica, igual no forro e na parede. */
export interface InsulationConfig {
  insulation_enabled: boolean;
  insulation_type: InsulationType;
  insulation_roll_m2: number;
}

export interface DrywallCeilingConfig extends InsulationConfig {
  enabled: boolean;
  board_type: BoardType;
  board_size: BoardSize;
  perimeter_profile: PerimeterProfile;
  perimeter_bar_m: number;
  /** Uma só para todos os itens do forro. */
  loss_pct: number;
  f530_m_m2: number;
  f530_bar_m: number;
  hangers_un_m2: number;
  screws_un_m2: number;
  /** Fita e massa das juntas. */
  finishing: boolean;
  tape_m_m2: number;
  tape_roll_m: number;
  compound_kg_m2: number;
  compound_pail_kg: number;
  /** Acessórios, desligados por padrão. */
  joiners_enabled: boolean;
  joiners_un_bar: number;
  metal_screws_enabled: boolean;
  metal_screws_un_m2: number;
  anchors_enabled: boolean;
  anchors_un_hanger: number;
}

export type DrywallWallSource = "SUPERFICIE" | "MANUAL";
export type DrywallProfile = "48" | "70" | "90";
export type DrywallTape = "PAPEL" | "TELADA";

export interface DrywallWallConfig extends InsulationConfig {
  enabled: boolean;
  /** SUPERFICIE: todas as paredes do cômodo, ou o muro inteiro. MANUAL: só o trecho informado. */
  source: DrywallWallSource;
  manual_length_m: number;
  manual_height_m: number;
  manual_openings_m2: number;
  board_type: BoardType;
  board_size: BoardSize;
  /** 1 ou 2. */
  boards_per_face: number;
  stud_spacing_cm: number;
  /** Só identifica guias e montantes. */
  profile_mm: DrywallProfile;
  profile_bar_m: number;
  loss_pct: number;
  /** Por metro de montante, em cada face. */
  screws_un_m: number;
  metal_screws_un_m2: number;
  finishing: boolean;
  tape_type: DrywallTape;
  /** Fita e massa por m² de cada face. */
  tape_m_m2: number;
  tape_roll_m: number;
  compound_kg_m2: number;
  compound_pail_kg: number;
}

/** Coluna JSON comum aos módulos que não têm coluna própria. */
export interface ExtrasConfig {
  openings: Opening[];
  /** De onde sai a área descontada das paredes; com a lista vazia, vale sempre a manual. */
  openings_source: "LISTA" | "MANUAL";
  finishes: FinishesConfig;
  /** Os três abaixo ficam ausentes ou nulos com o módulo desligado. */
  waterproofing?: WaterproofingConfig | null;
  drywall_ceiling?: DrywallCeilingConfig | null;
  drywall_wall?: DrywallWallConfig | null;
}

export interface RoomGeometryResult {
  surface_type: SurfaceType;
  perimeter_m: number;
  /** Área em uso: da lista de vãos ou a manual. */
  openings_area_m2: number;
  gross_wall_area_m2: number;
  net_wall_area_m2: number;
  floor_area_m2: number;
  ceiling_area_m2: number;
}

export interface MasonryResult {
  block_type: BlockType;
  block_label: string;
  mortar_mix: MortarMix;
  loss_pct: number;
  net_wall_area_m2: number;
  blocks_count: number;
  blocks_exact: number;
  mortar_volume_m3: number;
  cement_kg: number;
  cement_bags_50kg: number;
  sand_m3: number;
  lime_kg: number;
  lime_bags_20kg: number;
}

export interface PlasterLayerResult {
  name: string;
  area_m2: number;
  thickness_mm: number;
  leveling_mm: number;
  loss_pct: number;
  mix: MortarMix;
  volume_m3: number;
  cement_kg: number;
  sand_m3: number;
  lime_kg: number;
  water_liters: number;
}

export interface PlasterResult {
  loss_pct: number;
  layers: PlasterLayerResult[];
  total_volume_m3: number;
  cement_kg: number;
  cement_bags_50kg: number;
  sand_m3: number;
  lime_kg: number;
  lime_bags_20kg: number;
}

export interface TilingResult {
  laying_pattern: LayingPattern;
  loss_pct: number;
  floor_area_m2: number;
  wall_area_m2: number;
  net_area_m2: number;
  area_with_loss_m2: number;
  floor_area_with_loss_m2: number;
  wall_area_with_loss_m2: number;
  box_area_m2: number;
  wall_box_area_m2: number;
  boxes_count: number;
  floor_boxes_count: number;
  wall_boxes_count: number;
  floor_reserve_boxes: number;
  wall_reserve_boxes: number;
  adhesive_type: AdhesiveType;
  adhesive_kg: number;
  adhesive_bags_20kg: number;
  grout_kg: number;
}

export interface PaintingResult {
  loss_pct: number;
  paintable_area_m2: number;
  coats: number;
  sealer_liters: number;
  sealer_cans_18l: number;
  sealer_gallons_3_6l: number;
  putty_type: PuttyType;
  putty_kg: number;
  putty_pails_25kg: number;
  paint_liters: number;
  paint_cans_18l: number;
  paint_gallons_3_6l: number;
  paint_packaging: string;
}

export interface PiecesResult {
  unit: PieceUnit;
  depth_cm: number;
  loss_pct: number;
  side_m: number;
  pieces: { label: string; opening_m: number; length_m: number; quantity: number }[];
  quantity: number;
  length_m: number;
}

export interface FinishesResult {
  baseboard: {
    unit: BaseboardUnit;
    height_cm: number;
    bar_length_m: number;
    loss_pct: number;
    perimeter_m: number;
    doors_width_m: number;
    doors_source: "LISTA" | "MANUAL" | "NENHUM";
    net_length_m: number;
    length_m: number;
    bars_count: number | null;
  } | null;
  threshold: PiecesResult | null;
  sill: PiecesResult | null;
}

export interface WaterproofingResult {
  system: WaterproofingSystem;
  floor_area_m2: number;
  perimeter_m: number;
  doors_width_m: number;
  doors_source: "LISTA" | "MANUAL" | "NENHUM";
  upturn_height_m: number;
  upturn_area_m2: number;
  extra_area_m2: number;
  area_m2: number;
  consumption_per_m2: number;
  loss_pct: number;
  demand: number;
  demand_unit: "kg" | "m²";
  package_size: number;
  packages_count: number;
  primer_l_m2: number;
  primer_liters: number;
  protection: PlasterLayerResult | null;
  /** As áreas são sem a perda; os rolos valem para o cômodo isolado. */
  reinforcement: {
    width_m: number;
    strip_area_m2: number;
    extra_area_m2: number;
    loss_pct: number;
    demand_m2: number;
    roll_area_m2: number;
    rolls_count: number;
  } | null;
}

/** Demandas já com a perda; as contagens valem para o cômodo isolado. */
export interface DrywallCeilingResult {
  board_type: BoardType;
  board_size: BoardSize;
  perimeter_profile: PerimeterProfile;
  ceiling_area_m2: number;
  perimeter_m: number;
  loss_pct: number;
  boards_m2: number;
  boards_count: number;
  perimeter_length_m: number;
  perimeter_bar_m: number;
  perimeter_bars_count: number;
  f530_m: number;
  f530_bar_m: number;
  f530_bars_count: number;
  hangers_count: number;
  screws_count: number;
  tape_m: number;
  compound_kg: number;
  /** 0 com o acessório desligado. */
  joiners: number;
  metal_screws: number;
  anchors: number;
  insulation_m2: number;
}

export interface DrywallWallResult {
  source: DrywallWallSource;
  board_type: BoardType;
  board_size: BoardSize;
  boards_per_face: number;
  stud_spacing_cm: number;
  profile_mm: DrywallProfile;
  profile_bar_m: number;
  length_m: number;
  height_m: number;
  /** De uma face, sem os vãos. */
  area_m2: number;
  loss_pct: number;
  boards_m2: number;
  boards_count: number;
  guides_m: number;
  guides_bars_count: number;
  studs_count: number;
  studs_m: number;
  studs_bars_count: number;
  screws: number;
  long_screws: number;
  metal_screws: number;
  tape_m: number;
  compound_kg: number;
  insulation_m2: number;
}

export interface RoomCalculationSummary {
  geometry: RoomGeometryResult;
  masonry: MasonryResult | null;
  plaster: PlasterResult | null;
  tiling: TilingResult | null;
  painting: PaintingResult | null;
  finishes: FinishesResult | null;
  waterproofing: WaterproofingResult | null;
  drywall_ceiling: DrywallCeilingResult | null;
  drywall_wall: DrywallWallResult | null;
}

export interface RoomPayload {
  name: string;
  surface_type: SurfaceType;
  width_m: number;
  length_m: number;
  ceiling_height_m: number;
  openings_area_m2: number;
  masonry_config: MasonryConfig | null;
  plaster_config: PlasterConfig | null;
  tiling_config: TilingConfig | null;
  painting_config: PaintingConfig | null;
  extras_config: ExtrasConfig | null;
}

export interface RoomItem extends RoomPayload {
  id: string;
  project_id: string;
  calculation: RoomCalculationSummary;
  created_at: string;
  updated_at: string;
}

export type ElementType = "CONCRETO" | "TELHADO";
export type ConcreteShape = "SAPATA" | "PILAR" | "VIGA" | "LAJE" | "VOLUME";
/** Só identifica a peça: não muda o cálculo. */
export type ConcretePurpose = "VERGA" | "CALCADA";
export type ConcreteSupply = "OBRA" | "USINADO";
export type ConcreteMix = "1:2:3" | "1:2,5:3,5" | "1:3:4" | "CUSTOM";

export interface ConcreteConfig {
  shape: ConcreteShape;
  purpose: ConcretePurpose | null;
  quantity: number;
  length_m: number;
  width_m: number;
  height_m: number;
  /** null: a área da laje é comprimento × largura. */
  area_m2: number | null;
  thickness_mm: number;
  volume_m3: number;
  supply: ConcreteSupply;
  mix: ConcreteMix;
  cement_kg_m3: number;
  sand_m3_m3: number;
  gravel_m3_m3: number;
  /** 0: o traço-base, sem correção. */
  sand_bulking_pct: number;
  loss_pct: number;
}

/** Demandas já com a perda; os sacos valem para o elemento isolado. */
export interface ConcreteResult {
  volume_m3: number;
  loss_pct: number;
  volume_with_loss_m3: number;
  cement_kg: number;
  cement_bags_50kg: number;
  sand_m3: number;
  gravel_m3: number;
  water_liters: number;
}

export type RoofSystem = "CERAMICA" | "FIBROCIMENTO" | "METALICA";
export type RoofBase = "PROJECAO" | "AREA";
export type MetalModel = "SIMPLES" | "TERMOACUSTICA";
export type MetalSale = "M2" | "METRO";
export type SaleUnit = "BARRA" | "METRO";

export interface RoofConfig {
  system: RoofSystem;
  base: RoofBase;
  length_m: number;
  width_m: number;
  eave_m: number;
  waters: 1 | 2 | 4;
  slope_pct: number;
  area_m2: number;
  loss_pct: number;
  tiles_un_m2: number;
  sheet_width_m: number;
  sheet_length_m: number;
  side_overlap_m: number;
  end_overlap_m: number;
  metal_model: MetalModel;
  metal_sale: MetalSale;
  metal_width_m: number;
  ridge_enabled: boolean;
  /** null: o comprimento sugerido pelas medidas. */
  ridge_length_m: number | null;
  ridge_un_m: number;
  ridge_piece_m: number;
  ridge_sale: SaleUnit;
  ridge_bar_m: number;
  fixers_enabled: boolean;
  fixers_un_sheet: number;
  fixers_un_m2: number;
  battens_enabled: boolean;
  batten_spacing_m: number;
  batten_bar_m: number;
  rafters_enabled: boolean;
  rafter_spacing_m: number;
  rafter_bar_m: number;
  purlins_enabled: boolean;
  purlin_spacing_m: number;
  purlin_bar_m: number;
  /** null: a perda do telhado. */
  wood_loss_pct: number | null;
  gutter_enabled: boolean;
  gutter_length_m: number;
  flashing_enabled: boolean;
  flashing_length_m: number;
  trim_sale: SaleUnit;
  trim_bar_m: number;
  /** null: a perda do telhado. */
  trim_loss_pct: number | null;
}

export interface RoofResult {
  projected_area_m2: number | null;
  slope_factor: number | null;
  sloped_area_m2: number;
  ridge_length_m: number;
  /** Quantidades com a perda, arredondadas só para este telhado. */
  materials: { material: string; text: string; loss_pct: number }[];
}

export interface ConcretePayload {
  element_type: "CONCRETO";
  name: string;
  config: ConcreteConfig;
}

export interface RoofPayload {
  element_type: "TELHADO";
  name: string;
  config: RoofConfig;
}

/** Elemento da obra fora dos cômodos. */
export type ElementPayload = ConcretePayload | RoofPayload;

interface SavedElement {
  id: string;
  project_id: string;
  created_at: string;
  updated_at: string;
}

export type ConcreteElement = ConcretePayload & SavedElement & { calculation: ConcreteResult };
export type RoofElement = RoofPayload & SavedElement & { calculation: RoofResult };
export type ElementItem = ConcreteElement | RoofElement;

export interface ProjectPayload {
  name: string;
  usage_type: UsageType;
  notes?: string | null;
  technical_responsible?: string | null;
  art_rrt_number?: string | null;
  permit_number?: string | null;
  address?: string | null;
}

export interface ProjectSummary {
  id: string;
  name: string;
  usage_type: UsageType;
  notes: string | null;
  technical_responsible: string | null;
  art_rrt_number: string | null;
  permit_number: string | null;
  address: string | null;
  room_count: number;
  element_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectDetail extends ProjectSummary {
  rooms: RoomItem[];
  elements: ElementItem[];
}

export interface RoomTemplate {
  slug: string;
  name: string;
  description: string;
  modules: string[];
  room: RoomPayload;
}

export interface ProjectTemplate {
  slug: string;
  name: string;
  usage_type: UsageType;
  description: string;
  rooms_count: number;
  modules: string[];
}

export interface CalculationTerm {
  label: string;
  base_type: "area" | "linear" | "unit" | "volume";
  base_quantity: number;
  base_unit: string;
  consumption: number;
  consumption_unit: string;
  expression: string;
}

export interface CalculationPart {
  label: string;
  loss_pct: number;
  subtotal: number;
  formula: string;
}

export interface CalculationParcel {
  /** null: a demanda não vem de um cômodo, e room_name traz o nome da origem. */
  room_id: string | null;
  room_name: string;
  terms: CalculationTerm[];
  loss_pct: number;
  net_quantity: number;
  subtotal: number;
  unit: string;
  formula: string;
  parts?: CalculationPart[];
  reserve_boxes?: number;
  water_liters?: number;
}

export interface ItemCalculation {
  net_quantity: number;
  unrounded_quantity: number;
  unit: string;
  rounding: string;
  reserve?: string | null;
  water_note?: string | null;
  sand_note?: string | null;
  estimate_note?: string | null;
  parcels: CalculationParcel[];
}

export interface ShoppingListItem {
  item_key?: string | null;
  category: string;
  material: string;
  specification: string;
  quantity: number;
  unit: string;
  packaging_note: string | null;
  package_quantity?: number | null;
  stage?: ConstructionStage | null;
  calculation?: ItemCalculation | null;
}

export interface ShoppingListCategoryGroup {
  category: string;
  items: ShoppingListItem[];
}

export interface ShoppingListStage {
  stage: ConstructionStage;
  item_count: number;
  cement_hint: string | null;
  whatsapp_text: string | null;
}

export interface ShoppingListResponse {
  project_id: string;
  project_name: string;
  loss_override_pct: number | null;
  room_count: number;
  total_floor_area_m2: number;
  total_wall_area_m2: number;
  categories: ShoppingListCategoryGroup[];
  items: ShoppingListItem[];
  stages: ShoppingListStage[];
  cement_note?: string | null;
  /** Só vêm com concreto ou telhado na obra. */
  structural_note?: string | null;
  roof_note?: string | null;
  whatsapp_text?: string | null;
}

export interface PublicMaterial {
  material: string;
  specification: string;
  quantity: number;
  unit: string;
  quantity_text: string;
  packaging_note: string | null;
  formula: string | null;
  rounding: string | null;
}

/** Resposta da calculadora rápida, de um só cômodo e sem nada salvo. */
export interface PublicCalculation {
  room: {
    name: string;
    surface_type: SurfaceType;
    floor_area_m2: number;
    wall_area_m2: number;
    openings_area_m2: number;
  };
  item_count: number;
  stages: { stage: ConstructionStage; label: string; items: PublicMaterial[] }[];
  cement_note: string | null;
  whatsapp_text: string | null;
  disclaimer: string;
}

export type AuditStatus = "success" | "failure" | "blocked";

export interface AuditEvent {
  id: number;
  created_at: string;
  event_type: string;
  status: AuditStatus;
  actor_user_id: string | null;
  actor_name: string | null;
  actor_email: string | null;
  actor_label: string | null;
  ip_address: string;
  resource_type: string | null;
  resource_id: string | null;
  resource_label: string | null;
  details: Record<string, string | number | boolean> | null;
}

export interface AuditLogPage {
  items: AuditEvent[];
  total: number;
  page: number;
  page_size: number;
  retention_days: number;
}

export interface AuditLogFilters {
  page: number;
  pageSize: number;
  days: number;
  eventType: string;
  status: AuditStatus | "";
  q: string;
}

export type PurchaseStatus = "PENDENTE" | "PARCIAL" | "COMPRADO" | "EXCESSO" | "CONFERIDO";

/** Quantidades e valores das compras chegam como texto decimal, com ponto, para não perder precisão. */
export interface PurchaseEntry {
  id: string;
  quantity: string;
  unit_price: string | null;
  total_paid: string | null;
  purchased_on: string;
  supplier: string | null;
  note: string | null;
}

export interface PurchaseTotals {
  item_count: number;
  done_count: number;
  over_count: number;
  unpriced_count: number;
  spent: string;
  planned_total: string | null;
  value_deviation: string | null;
}

export interface PurchaseStage extends PurchaseTotals {
  stage: ConstructionStage;
}

export interface PurchaseItem {
  item_key: string;
  stage: ConstructionStage;
  material: string;
  specification: string;
  unit: string;
  packaging_note: string | null;
  in_budget: boolean;
  budgeted: string;
  purchased: string;
  remaining: string;
  excess: string;
  quantity_deviation: string;
  status: PurchaseStatus;
  checked: boolean;
  done: boolean;
  planned_unit_price: string | null;
  planned_total: string | null;
  spent: string;
  unpriced_count: number;
  value_deviation: string | null;
  entries: PurchaseEntry[];
}

export interface BudgetChange {
  item_key: string;
  material: string;
  unit: string;
  budgeted: string | null;
  current: string | null;
}

export interface PurchaseSummary {
  project_id: string;
  started_at: string | null;
  budgeted_at: string | null;
  diverged: boolean;
  changes: BudgetChange[];
  totals: PurchaseTotals | null;
  stages: PurchaseStage[];
  items: PurchaseItem[];
}

export interface PurchaseEntryPayload {
  quantity?: string;
  buy_remaining?: boolean;
  unit_price: string | null;
  total_paid: string | null;
  purchased_on: string;
  supplier: string | null;
  note: string | null;
}

/** Dois cenários de um cômodo, calculados sem salvar nada. */
export interface ComparisonPayload {
  a: RoomPayload;
  b: RoomPayload;
  loss_override_pct: number | null;
}

/** O que recebe preço na loja: sacos, caixas ou, na tinta, latas e galões. */
export interface PurchaseUnit {
  unit: string;
  quantity: number;
}

export interface ComparedItem {
  item_key: string;
  material: string;
  specification: string;
  quantity: number;
  unit: string;
  quantity_text: string;
  packaging_note: string | null;
  packages: PurchaseUnit[];
  /** Memória de cálculo. Uma revisão salva não a guarda. */
  formula: string | null;
  rounding: string | null;
}

export interface ComparisonRow {
  key: string;
  stage: ConstructionStage;
  /** Um só preço vale para os dois lados. */
  same_product: boolean;
  a: ComparedItem | null;
  b: ComparedItem | null;
  difference: number | null;
  difference_pct: number | null;
}

export interface ScenarioSummary {
  floor_area_m2: number;
  wall_area_m2: number;
  item_count: number;
  cement_note: string | null;
}

export interface ComparisonResponse {
  a: ScenarioSummary;
  b: ScenarioSummary;
  loss_override_pct: number | null;
  stages: { stage: ConstructionStage; label: string; items_a: number; items_b: number; changed: number }[];
  rows: ComparisonRow[];
}

export interface RevisionInfo {
  /** Id, número e data são null no estado atual da obra. */
  id: string | null;
  revision_number: number | null;
  note: string | null;
  global_loss_pct: number | null;
  created_at: string | null;
  room_count: number;
  element_count: number;
  item_count: number;
}

export interface Revision extends RevisionInfo {
  id: string;
  revision_number: number;
  created_at: string;
}

export interface RevisionList {
  limit: number;
  /** Da mais nova para a mais antiga. */
  revisions: Revision[];
}

export interface RestoredParts {
  updated: number;
  recreated: number;
  removed: number;
}

export interface RevisionRestore {
  revision: Revision;
  /** O estado anterior, salvo antes; null se a obra estava vazia. */
  safety_revision: Revision | null;
  rooms: RestoredParts;
  elements: RestoredParts;
  unchanged: string[];
}

/** Um cômodo ou elemento que não é igual nos dois lados. */
export interface PartChange {
  id: string;
  name: string;
  kind: string;
  measures: string;
  status: "added" | "removed" | "changed";
  changes: { field: string; a: string; b: string }[];
}

export interface RevisionComparison {
  a: RevisionInfo;
  b: RevisionInfo;
  rooms: PartChange[];
  elements: PartChange[];
  materials: ComparisonResponse;
}
