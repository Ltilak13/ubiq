import { eq } from 'drizzle-orm';
import { items } from '../src/schema.js';
import { type Result, type openInventory } from '../src/inventory.js';

/** The service that an example runs against. */
export type Service = ReturnType<typeof openInventory>;

/** Each operation word of an example table and the call of the service that it runs. */
export type Binding = (service: Service, args: string[]) => Result;

export const bindings: Record<string, Binding> = {
  reserve: (service, [reservationId, itemId, quantity]) =>
    service.reserve({ reservationId, itemId, quantity: Number(quantity) }),
  release: (service, [reservationId]) => service.release({ reservationId }),
};

/** Put the starting stock of an example in the service. */
export function seed(service: Service, itemId: string, units: number): void {
  service.db.insert(items).values({ id: itemId, available: units }).run();
}

export function unitsOf(service: Service, itemId: string): number | undefined {
  return service.db.select().from(items).where(eq(items.id, itemId)).get()?.available;
}

/** The word that a table uses for the result of a step: `ok`, or the error. */
export function observe(outcome: Result): string {
  return outcome.ok ? 'ok' : outcome.error;
}

/** Run an operation by the words of a table cell. An unregistered operation is a failure the caller reports. */
export function runWords(service: Service, words: string, registry: Record<string, Binding> = bindings): string {
  const [operation = '', ...args] = words.trim().split(/\s+/);
  if (!Object.hasOwn(registry, operation)) throw new Error(`the operation "${operation}" has no binding. Register it in scripts/bindings.ts`);
  return observe(registry[operation]!(service, args));
}
