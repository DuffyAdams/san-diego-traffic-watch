import { test, expect } from '@playwright/test';

// Isolated real components: no map/network timing or unrelated UI workflows.
async function mountComponent(page, name, props) {
  await page.route('**/ui-regression-harness', route => route.fulfill({
    contentType: 'text/html', body: '<html><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body style="margin:0"><div id="fixture"></div></body></html>',
  }));
  await page.goto('/ui-regression-harness');
  await page.evaluate(async ({ name, props }) => {
    const { createClassComponent } = await import('/node_modules/.vite/deps/svelte_legacy.js');
    await import('/src/app.css');
    const { default: Component } = await import(`/src/components/feed/${name}.svelte`);
    window.fixtureProps = props;
    window.fixture = createClassComponent({ component: Component, target: document.querySelector('#fixture'), props });
    window.fixture.$on('toggleDescription', () => {
      const post = props.post || props.posts[0];
      const updated = { ...post, showFullDescription: !post.showFullDescription };
      props = name === 'PostCard' ? { ...props, post: updated } : { ...props, posts: [updated] };
      window.fixture.$set(props);
    });
  }, { name, props });
}

const event = {
  id: 'test-1', compositeId: 'test-1', time: 'Sep 23 at 5:36 PM',
  type: 'Traffic collision involving multiple vehicles',
  location: 'Interstate 5 southbound near Main Street offramp and the adjacent intersection',
  description: 'Reported details with enough text to require expansion. '.repeat(10),
  comments: [], likes: 0, active: false,
};

for (const name of ['PostCard', 'PostTable']) {
  test(`${name} description control remains right aligned and accessible in both states`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const positions = [];
    const post = { ...event, showFullDescription: false };
    await mountComponent(page, name, name === 'PostCard' ? { post, animateFeedEntrance: false } : { posts: [post], expandedPostId: post.id, animateFeedEntrance: false });
    const button = page.locator('.more-button');
    for (const expanded of [false, true, false]) {
      await expect(button).toHaveAttribute('aria-expanded', String(expanded));
      await expect(button).toHaveAccessibleName(expanded ? /collapse description/i : /expand description/i);
      const bounds = await button.boundingBox();
      const parent = await page.locator('.description-text').boundingBox();
      expect(Math.abs(bounds.x + bounds.width - parent.x - parent.width)).toBeLessThan(1);
      expect(bounds.width).toBeGreaterThanOrEqual(44);
      positions.push(bounds.x);
      await button.focus();
      await expect(button).toBeFocused();
      await button.press(expanded ? "Space" : "Enter");
    }
    expect(Math.abs(positions[0] - positions[1])).toBeLessThan(1);
  });
}
