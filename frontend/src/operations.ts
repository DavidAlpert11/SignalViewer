/* ARCH-3: the operations on signals as the backend describes them (svcore/operations: a card each), read once before the
   UI starts - the menus, Create, Ctrl+K and Make also for ask here and name no operation themselves. */
import { api, type OperationCard, type Words } from "./api";
import { useApp } from "./store";

let cards: OperationCard[] = [];

/** Before the first drawing (main.tsx). A failure leaves the app with the operations not described by a card yet. */
export async function loadOperations(): Promise<void> {
  try { cards = await api.operations(); } catch (e) { console.error("operations", e); }
}
/** For the unit tests (test/setup.ts). */
export const setOperations = (c: OperationCard[]) => { cards = c; };

export const card = (op: string | undefined): OperationCard | undefined => cards.find((c) => c.id === op);
export const cardsOf = (takes: OperationCard["takes"]): OperationCard[] => cards.filter((c) => c.takes === takes);
export const offeredIn = (place: string): OperationCard[] => cards.filter((c) => c.offered.includes(place));
export const inWords = (w: Words): string => w[useApp.getState().lang];
