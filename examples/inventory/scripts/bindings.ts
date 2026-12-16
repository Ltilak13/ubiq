import { eq } from 'drizzle-orm';
import { items } from '../src/schema.js';
import { type Result } from '../src/inventory.js';

/** The part of the service that an example may call. */
export interface Service {
  reserve(input: unknown): Result;
  release(input: unknown): Result;
  db: { select(): { from(table: typeof items): { where(condition: ReturnType<typeof eq>): { get(): { available: number } | undefined } } } };
}

/** Each operation word of an example table and the call of the service that it runs. */
export type Binding = (service: Service, args: string[]) => Result;

export const bindings: Record<string, Binding> = {
  reserve: (service, [reservationId, itemId, quantity]) =>
    service.reserve({ reservationId, itemId, quantity: Number(quantity) }),
  release: (service, [reservationId]) => service.release({ reservationId }),
};

export function unitsOf(service: Service, itemId: string): number | undefined {
  return service.db.select().from(items).where(eq(items.id, itemId)).get()?.available;
}
