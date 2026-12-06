export const EXAMPLE_MISS_NAME = '演示用规范（虚构，非工程引用）';
export const EXAMPLE_MISS_CODE = 'GB 999999-2099';

// Reserved by both name and code, so a normal unknown reference still goes
// through actual verification and the fabricated demo never goes outside the page.
export function isExampleMiss(code?: string | null, name?: string | null): boolean {
    return code?.trim() === EXAMPLE_MISS_CODE && name?.trim() === EXAMPLE_MISS_NAME;
}
